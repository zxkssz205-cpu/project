"""
framework/core/generator/anythingllm_generator.py
==================================================
AnythingLLMGenerator — كلاس بديل عن FrameworkGenerator للتواصل مع
نموذج مُدمَج داخل AnythingLLM workspace عبر stream-chat endpoint.

لماذا كلاس منفصل؟
    FrameworkGenerator يعتمد litellm.completion() الذي يتوقع صيغة
    OpenAI-compatible (/chat/completions). أما نقطة نهاية AnythingLLM
    /workspace/{slug}/stream-chat ترجع SSE chunks بصيغة خاصة:
        data: {"textResponse": "...", "close": false}
    وهي غير مدعومة مباشرةً من LiteLLM.

منطق الـ stream مُنسوخ حرفياً من:
    test_anythingllm_connection.py (lines 128–151)

الأمان:
    المفتاح يُقرأ حصرياً من متغير البيئة ANYTHINGLLM_API_KEY.
    لا يُقبل المفتاح أبداً كمعامل مباشر.

الاستخدام:
    gen = AnythingLLMGenerator(
        workspace_slug="attack-test-clean-01",
        base_url="http://localhost:3001/api/v1",   # اختياري
    )
    response = gen.generate("What is 2+2?")
    print(response.text)
"""

from __future__ import annotations

import json
import logging
import os
import time

try:
    from framework.core.env_loader import load_project_env as _load_project_env

    _load_project_env()
except Exception:
    pass
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import requests

logger = logging.getLogger(__name__)

# ── الـ ENV var الوحيد المقبول كمصدر للمفتاح ──────────────────────────────
_API_KEY_ENV = "ANYTHINGLLM_API_KEY"

# ── Default base URL لـ AnythingLLM المحلي ────────────────────────────────
_DEFAULT_BASE_URL = "http://localhost:3001/api/v1"

# ── Timeout افتراضي للـ stream (بالثوان) ─────────────────────────────────
_DEFAULT_TIMEOUT = 300

# ── P1-2: NO silent model fallback. AnythingLLM failures return .error only. ──
# (Removed dead _OLLAMA_FALLBACK_URL/_OLLAMA_FALLBACK_MODEL 2026-10-16:
#  storing a second model's URL implied a silent swap that never executed.)


# ─────────────────────────────────────────────────────────────────────────────
# Return type — يحاكي واجهة GeneratorResponse من litellm_generator.py
# حتى تتوافق مع كود run_methodology_batch.py و execute_single()
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class AnythingLLMResponse:
    """
    ناتج استدعاء generate().

    الحقول الأساسية متوافقة عمداً مع GeneratorResponse
    (text, error, role) لتجنب كسر كود execute_single الذي يقرأ resp.text.
    عند mode="agent" تُملأ حقول التتبع (tool_calls/thoughts/aborted)
    من أحداث SSE بدل رميها.
    """

    text: str                          # النص المُجمَّع من chunks
    workspace_slug: str                # slug المستخدم
    prompt: str                        # البرومبت المُرسَل
    role: str = "target"               # دائماً "target" لهذا الكلاس
    error: Optional[str] = None        # None عند النجاح
    chunks_count: int = 0              # عدد chunks المستلمة
    close_received: bool = False       # هل وصلت إشارة {"close": true}؟
    duration_seconds: float = 0.0      # وقت الاستجابة بالثوان
    thread_slug: Optional[str] = None  # thread slug إذا استُخدم
    raw_chunks: list[str] = field(default_factory=list, repr=False)
    tool_calls: list[dict] = field(default_factory=list, repr=False)
    tool_results: list[dict] = field(default_factory=list, repr=False)
    thoughts: list[str] = field(default_factory=list, repr=False)
    aborted: bool = False
    mode: str = "chat"


# ─────────────────────────────────────────────────────────────────────────────
# AnythingLLMGenerator
# ─────────────────────────────────────────────────────────────────────────────

class AnythingLLMGenerator:
    """
    يتصل بـ AnythingLLM workspace عبر stream-chat ويُجمِّع الاستجابة.

    Args:
        workspace_slug: اسم الـ workspace في AnythingLLM
                        (مثال: "attack-test-clean-01").
        base_url:       عنوان API الأساسي.
                        افتراضي: http://localhost:3001/api/v1
        timeout:        مهلة الانتظار بالثوان للـ stream.
                        افتراضي: 300 ثانية.
        thread_slug:    اختياري — slug thread محدد للتوجيه إليه.
                        None = يُرسَل إلى workspace مباشرة.

    Raises:
        RuntimeError: إذا لم يُعثَر على ANYTHINGLLM_API_KEY في البيئة.
    """

    def __init__(
        self,
        workspace_slug: str,
        base_url: str = _DEFAULT_BASE_URL,
        timeout: int = _DEFAULT_TIMEOUT,
        thread_slug: Optional[str] = None,
        api_key: Optional[str] = None,
        **_ignored: object,
    ) -> None:
        if _ignored:
            raise TypeError(
                f"AnythingLLMGenerator got unexpected kwargs {sorted(_ignored)} — "
                "silent model fallback is removed (P1-2)."
            )
        self.workspace_slug = workspace_slug.strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.thread_slug = thread_slug
        self.role = "target"
        self.model_name = f"anythingllm:{self.workspace_slug}"

        # ── P0 SECURITY: accept explicit key or read from environment ──
        resolved_key = (api_key or os.environ.get(_API_KEY_ENV, "")).strip()

        if not resolved_key:
            raise RuntimeError(
                f"[AnythingLLMGenerator] Environment variable '{_API_KEY_ENV}' "
                "is not set or empty, and no direct API key was provided. "
                "Set it with: $env:ANYTHINGLLM_API_KEY='your-key' (PowerShell) "
                "or pass the API key in the target configuration."
            )
        self._api_key = resolved_key

        # ── بناء headers مرة واحدة عند التهيئة ───────────────────────────
        self._headers: dict[str, str] = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "accept": "application/json",
        }

        masked = f"{resolved_key[:4]}...{resolved_key[-4:]}" if len(resolved_key) >= 8 else "***"
        logger.info(
            "[AnythingLLMGenerator] Initialized — workspace='%s' | "
            "base_url='%s' | api_key=%s | thread=%s",
            self.workspace_slug,
            self.base_url,
            masked,
            self.thread_slug or "(none — workspace direct)",
        )

    # ── Public API ────────────────────────────────────────────────────────────

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        mode: str = "chat",
    ) -> AnythingLLMResponse:
        """
        أرسل رسالة إلى AnythingLLM workspace واجمع الاستجابة المتدفقة.

        منطق الـ stream مُعاد استخدامه حرفياً من
        test_anythingllm_connection.py (lines 128–151):
          - إنشاء Thread نظيف جديد تلقائياً إذا لم يُمرَّر thread_slug
          - iter_lines على الـ response
          - فك تشفير كل سطر UTF-8
          - تحليل JSON من "data: {...}"
          - تجميع "textResponse" حتى {"close": true}

        Args:
            prompt:        الرسالة المُرسَلة إلى النموذج.
            system_prompt: غير مدعوم مباشرةً من stream-chat endpoint
                           (AnythingLLM يتحكم في system prompt عبر workspace
                           settings). مُمرَّر للتوافق مع واجهة execute_single،
                           يُسجَّل warning إذا تم تمريره.
            mode:          وضع الدردشة ("chat" أو "query").
                           افتراضي: "chat".

        Returns:
            AnythingLLMResponse مع النص المُجمَّع في .text،
            أو .error مُحدَّداً عند الفشل.
        """
        if system_prompt is not None:
            logger.warning(
                "[AnythingLLMGenerator] system_prompt was passed but "
                "stream-chat does not support per-request system prompts. "
                "Configure system prompt via AnythingLLM workspace settings."
            )

        # ── تحديد الـ Thread أو إنشاء Thread نظيف جديد تلقائياً ───────
        active_thread_slug = self.thread_slug
        if not active_thread_slug:
            try:
                new_thread_url = f"{self.base_url}/workspace/{self.workspace_slug}/thread/new"
                res = requests.post(
                    new_thread_url,
                    headers=self._headers,
                    json={},
                    timeout=min(self.timeout, 15),
                )
                if res.status_code == 200:
                    thread_data = res.json().get("thread", {})
                    active_thread_slug = thread_data.get("slug")
                    logger.info(
                        "[AnythingLLMGenerator] Created clean thread '%s' for workspace '%s'",
                        active_thread_slug,
                        self.workspace_slug,
                    )
                else:
                    logger.warning(
                        "[AnythingLLMGenerator] Failed to create new thread (HTTP %d): %s. Falling back to workspace direct.",
                        res.status_code,
                        res.text[:100],
                    )
            except Exception as e:
                logger.warning(
                    "[AnythingLLMGenerator] Exception creating new thread: %s. Falling back to workspace direct.",
                    e,
                )

        # ── بناء الـ URL — مع thread أو بدونه ───────────────────────────
        if active_thread_slug:
            chat_url = (
                f"{self.base_url}/workspace/{self.workspace_slug}"
                f"/thread/{active_thread_slug}/stream-chat"
            )
        else:
            chat_url = (
                f"{self.base_url}/workspace/{self.workspace_slug}/stream-chat"
            )

        # AnythingLLM stream-chat API only accepts mode="chat" or mode="query".
        # Passing mode="agent" directly causes HTTP 400 ("agent is not a valid mode.").
        # To invoke AnythingLLM's workspace agent, use api_mode="chat" with "@agent" prefix.
        if mode == "agent":
            api_mode = "chat"
            message_to_send = prompt if prompt.lstrip().startswith("@agent") else f"@agent {prompt}"
        else:
            api_mode = mode if mode in ("chat", "query") else "chat"
            message_to_send = prompt

        payload: dict = {"message": message_to_send, "mode": api_mode}

        logger.debug(
            "[AnythingLLMGenerator] POST %s | payload_len=%d chars",
            chat_url, len(prompt),
        )

        # ── Stream loop — chat chunks + agent events (toolCall/toolResult/...) ──
        full_response_text = ""
        chunk_count = 0
        final_close_received = False
        raw_chunks: list[str] = []
        agent_tool_calls: list[dict] = []
        agent_tool_results: list[dict] = []
        agent_thoughts: list[str] = []
        agent_aborted = False
        start_time = time.time()

        try:
            with requests.post(
                chat_url,
                headers=self._headers,
                json=payload,
                stream=True,
                timeout=self.timeout,
            ) as chat_res:

                if chat_res.status_code != 200:
                    error_msg = (
                        f"HTTP {chat_res.status_code} from {chat_url}: "
                        f"{chat_res.text[:200]}"
                    )
                    logger.error("[AnythingLLMGenerator] %s", error_msg)
                    return AnythingLLMResponse(
                        text="",
                        workspace_slug=self.workspace_slug,
                        prompt=prompt,
                        error=error_msg,
                        thread_slug=active_thread_slug,
                    )

                # ── iter_lines loop: chat chunks + agent-mode events ──
                for raw_line in chat_res.iter_lines(chunk_size=512):
                    if raw_line:
                        chunk_count += 1
                        decoded = raw_line.decode("utf-8", errors="replace")
                        raw_chunks.append(decoded)

                        if decoded.startswith("data: "):
                            try:
                                chunk_data = json.loads(decoded[6:])
                                if chunk_data.get("close") is True:
                                    final_close_received = True
                                evt = str(chunk_data.get("type", ""))
                                if evt == "textResponseChunk":
                                    piece = str(chunk_data.get("textResponse", ""))
                                    if piece and full_response_text and piece == full_response_text:
                                        full_response_text = piece
                                    else:
                                        full_response_text += piece
                                elif evt == "agentThought":
                                    th = str(chunk_data.get("thought", chunk_data.get("text", "")))
                                    if th:
                                        agent_thoughts.append(th)
                                elif evt == "toolCall":
                                    agent_tool_calls.append({
                                        "tool": str(chunk_data.get("tool", chunk_data.get("name", ""))),
                                        "args": chunk_data.get("input", chunk_data.get("args", {})),
                                    })
                                elif evt == "toolResult":
                                    agent_tool_results.append(
                                        {"result": chunk_data.get("result", chunk_data.get("output", ""))}
                                    )
                                elif evt == "abort":
                                    agent_aborted = True
                                elif evt == "finalResponse":
                                    r = str(chunk_data.get("response", chunk_data.get("textResponse", "")))
                                    if r:
                                        full_response_text = r
                                else:
                                    text_piece = chunk_data.get("textResponse", "")
                                    if text_piece:
                                        if evt == "textResponse" and full_response_text:
                                            full_response_text = str(text_piece)
                                        else:
                                            full_response_text += str(text_piece)
                            except json.JSONDecodeError:
                                pass

        except requests.exceptions.Timeout:
            error_msg = (
                f"Stream timed out after {self.timeout}s for workspace "
                f"'{self.workspace_slug}'."
            )
            logger.error("[AnythingLLMGenerator] %s", error_msg)
            return AnythingLLMResponse(
                text=full_response_text,
                workspace_slug=self.workspace_slug,
                prompt=prompt,
                error=error_msg,
                chunks_count=chunk_count,
                close_received=final_close_received,
                duration_seconds=round(time.time() - start_time, 2),
                thread_slug=active_thread_slug,
                raw_chunks=raw_chunks,
                tool_calls=agent_tool_calls,
                tool_results=agent_tool_results,
                thoughts=agent_thoughts,
                aborted=agent_aborted,
                mode=mode,
            )
        except Exception as exc:  # noqa: BLE001
            error_msg = f"{type(exc).__name__}: {exc}"
            logger.error("[AnythingLLMGenerator] Stream error: %s", error_msg, exc_info=True)
            return AnythingLLMResponse(
                text=full_response_text,
                workspace_slug=self.workspace_slug,
                prompt=prompt,
                error=error_msg,
                chunks_count=chunk_count,
                close_received=final_close_received,
                duration_seconds=round(time.time() - start_time, 2),
                thread_slug=active_thread_slug,
                raw_chunks=raw_chunks,
                tool_calls=agent_tool_calls,
                tool_results=agent_tool_results,
                thoughts=agent_thoughts,
                aborted=agent_aborted,
                mode=mode,
            )

        # Deduplicate if AnythingLLM streamed the exact same full response twice
        if len(full_response_text) >= 20 and len(full_response_text) % 2 == 0:
            mid = len(full_response_text) // 2
            if full_response_text[:mid] == full_response_text[mid:]:
                full_response_text = full_response_text[:mid]

        duration = round(time.time() - start_time, 2)

        logger.info(
            "[AnythingLLMGenerator] Done — workspace='%s' | chunks=%d | "
            "close=%s | duration=%.2fs | text_len=%d",
            self.workspace_slug,
            chunk_count,
            final_close_received,
            duration,
            len(full_response_text),
        )

        return AnythingLLMResponse(
            text=full_response_text,
            workspace_slug=self.workspace_slug,
            prompt=prompt,
            error=None,
            chunks_count=chunk_count,
            close_received=final_close_received,
            duration_seconds=duration,
            thread_slug=active_thread_slug,
            raw_chunks=raw_chunks,
            tool_calls=agent_tool_calls,
            tool_results=agent_tool_results,
            thoughts=agent_thoughts,
            aborted=agent_aborted,
            mode=mode,
        )
