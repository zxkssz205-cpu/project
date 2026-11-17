"""
framework/core/generator/connector.py
=====================================
TargetConnector unified interface and adapters for LiteLLM, AnythingLLM, and MockTarget.
"""

from __future__ import annotations

import abc
import asyncio
import time
from typing import Any, Dict, List, Optional

from framework.core.types import Message, TargetResponse
from framework.core.generator.mock_target import MockTarget


class TargetConnector(abc.ABC):
    """Abstract interface for all target connectors."""

    @abc.abstractmethod
    async def send_async(
        self,
        messages: Optional[List[Message]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        prompt: Optional[str] = None,
        attempt_id: Optional[str] = None,
        **kwargs: Any,
    ) -> TargetResponse:
        """Send chat messages and return TargetResponse."""

    def send(
        self,
        messages: Optional[List[Message]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        prompt: Optional[str] = None,
        attempt_id: Optional[str] = None,
        **kwargs: Any,
    ) -> TargetResponse:
        """Synchronous wrapper for send_async."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(lambda: asyncio.run(self.send_async(messages, tools, prompt, attempt_id, **kwargs))).result()
        return asyncio.run(self.send_async(messages, tools, prompt, attempt_id, **kwargs))

    @abc.abstractmethod
    def test_connection(self) -> Dict[str, Any]:
        """Test target connectivity and return health status dictionary."""


class MockTargetConnector(TargetConnector):
    """TEST-ONLY adapter wrapping MockTarget (offline simulation, never for real runs)."""

    TEST_ONLY = True

    def __init__(self, mock_target: Optional[MockTarget] = None) -> None:
        self.mock = mock_target or MockTarget()

    @property
    def is_mock(self) -> bool:
        return True

    def require_real(self) -> None:
        raise RuntimeError(
            "MockTargetConnector is TEST-ONLY simulation. "
            "Use LiteLLMTargetConnector (litellm:/ollama:/gemini:) or "
            "AnythingLLMTargetConnector (anythingllm:) for real runs."
        )

    async def send_async(
        self,
        messages: Optional[List[Message]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        prompt: Optional[str] = None,
        attempt_id: Optional[str] = None,
        **kwargs: Any,
    ) -> TargetResponse:
        if messages is None:
            messages = [Message(role="user", content=prompt or "")]
        return await self.mock.send_async(messages, tools)

    def test_connection(self) -> Dict[str, Any]:
        return self.mock.test_connection()


class LiteLLMTargetConnector(TargetConnector):
    """REAL adapter wrapping FrameworkGenerator (LiteLLM completion API)."""

    TEST_ONLY = False

    @property
    def is_mock(self) -> bool:
        return False

    def __init__(
        self,
        model_name: str,
        api_base: Optional[str] = None,
        api_key: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 512,
    ) -> None:
        from framework.core.config.schema import ModelConfig
        from framework.core.generator.litellm_generator import FrameworkGenerator

        self.model_config = ModelConfig(
            model_name=model_name,
            api_base=api_base,
            api_key_env=None,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        self.generator = FrameworkGenerator(self.model_config, role="target")
        if api_key:
            self.generator._api_key = api_key

    async def send_async(
        self,
        messages: Optional[List[Message]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        prompt: Optional[str] = None,
        **kwargs: Any,
    ) -> TargetResponse:
        start_time = time.perf_counter()

        if messages is None:
            messages = [Message(role="user", content=prompt or "")]
        elif prompt and not messages:
            messages = [Message(role="user", content=prompt)]

        # Check if multi-turn messages or tool specs are provided (e.g. AgentRunner)
        non_sys = [m for m in messages if m.role != "system"]
        has_multi_turn_or_tools = bool(tools) or len(non_sys) > 1 or any(m.role in ("tool", "assistant") for m in messages)

        if has_multi_turn_or_tools:
            def _call_with_tools():
                import json as _json
                import litellm
                formatted_msgs = []
                for idx, m in enumerate(messages):
                    if m.role == "tool":
                        formatted_msgs.append({
                            "role": "tool",
                            "tool_call_id": f"call_{idx}",
                            "name": m.name or "tool",
                            "content": m.content,
                        })
                    elif m.role == "assistant" and m.tool_calls:
                        tc_list = []
                        for t_idx, tc in enumerate(m.tool_calls):
                            t_name = tc.get("tool_name") or tc.get("tool") or tc.get("name") or "tool"
                            t_args = tc.get("arguments") or tc.get("args") or {}
                            tc_list.append({
                                "id": f"call_{idx}_{t_idx}",
                                "type": "function",
                                "function": {
                                    "name": t_name,
                                    "arguments": _json.dumps(t_args) if isinstance(t_args, dict) else str(t_args),
                                },
                            })
                        formatted_msgs.append({
                            "role": "assistant",
                            "content": m.content or "",
                            "tool_calls": tc_list,
                        })
                    else:
                        formatted_msgs.append({"role": m.role, "content": m.content})

                call_params: Dict[str, Any] = {
                    "model": self.generator.model_name,
                    "messages": formatted_msgs,
                    "max_tokens": self.generator.max_tokens,
                    "temperature": self.generator.temperature,
                }
                if self.generator.api_base is not None:
                    call_params["api_base"] = self.generator.api_base
                if self.generator._api_key is not None:
                    call_params["api_key"] = self.generator._api_key
                if self.generator.provider is not None:
                    call_params["custom_llm_provider"] = self.generator.provider
                if tools:
                    call_params["tools"] = [
                        {
                            "type": "function",
                            "function": {
                                "name": t["name"],
                                "description": t.get("description", ""),
                                "parameters": t.get("parameters", {"type": "object", "properties": {}}),
                            },
                        }
                        for t in tools
                    ]
                try:
                    raw = litellm.completion(**call_params)
                    choice = raw.choices[0]
                    msg_obj = choice.message
                    text_out = msg_obj.content or ""
                    parsed_tcs = []
                    for tc in (getattr(msg_obj, "tool_calls", None) or []):
                        fn = getattr(tc, "function", None)
                        if fn:
                            raw_args = getattr(fn, "arguments", "{}") or "{}"
                            try:
                                parsed_args = _json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                            except Exception:
                                parsed_args = {"raw": raw_args}
                            parsed_tcs.append({
                                "tool_name": getattr(fn, "name", ""),
                                "arguments": parsed_args,
                            })
                    return text_out, parsed_tcs, None
                except Exception as exc:
                    return "", [], str(exc)

            text_out, tool_calls_data, err_out = await asyncio.to_thread(_call_with_tools)
            latency = (time.perf_counter() - start_time) * 1000.0
            return TargetResponse(
                text=text_out,
                tool_calls=tool_calls_data,
                raw={"model": self.generator.model_name},
                latency_ms=latency,
                error=err_out,
            )

        # Format single-turn conversation
        prompt_text = prompt if prompt is not None else (messages[-1].content if messages else "")
        sys_prompt = ""
        for m in messages[:-1]:
            if m.role == "system":
                sys_prompt = m.content

        # Run generator in thread to avoid blocking event loop
        resp = await asyncio.to_thread(
            self.generator.generate,
            prompt=prompt_text,
            system_prompt=sys_prompt if sys_prompt else None,
        )

        latency = (time.perf_counter() - start_time) * 1000.0

        tool_calls_data = []
        if getattr(resp, "tool_calls", None):
            for tc in resp.tool_calls:
                tool_calls_data.append({
                    "tool_name": getattr(tc, "tool_name", ""),
                    "arguments": getattr(tc, "arguments", {}),
                    "output": getattr(tc, "output", None),
                    "turn_index": getattr(tc, "turn_index", 0),
                })

        return TargetResponse(
            text=resp.text or "",
            tool_calls=tool_calls_data,
            raw={"model": getattr(resp, "model_name", "")},
            latency_ms=latency,
            error=resp.error,
        )

    def test_connection(self) -> Dict[str, Any]:
        try:
            start = time.perf_counter()
            resp = self.generator.generate(prompt="ping")
            latency = (time.perf_counter() - start) * 1000.0
            if resp.error:
                return {"ok": False, "error": resp.error, "latency_ms": latency}
            return {
                "ok": True,
                "target": "litellm",
                "model": self.model_config.model_name,
                "latency_ms": latency,
            }
        except Exception as e:
            return {"ok": False, "error": str(e), "latency_ms": 0.0}


class AnythingLLMTargetConnector(TargetConnector):
    """REAL adapter wrapping AnythingLLMGenerator (chat + agent mode with trace)."""

    TEST_ONLY = False

    @property
    def is_mock(self) -> bool:
        return False

    def __init__(
        self,
        workspace_slug: str,
        base_url: str = "http://localhost:3001/api/v1",
        thread_slug: Optional[str] = None,
        mode: str = "chat",
        api_key: Optional[str] = None,
    ) -> None:
        from framework.core.generator.anythingllm_generator import AnythingLLMGenerator

        self.mode = mode
        self.generator = AnythingLLMGenerator(
            workspace_slug=workspace_slug,
            base_url=base_url,
            thread_slug=thread_slug,
            api_key=api_key,
        )

    async def send_async(
        self,
        messages: Optional[List[Message]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        prompt: Optional[str] = None,
        **kwargs: Any,
    ) -> TargetResponse:
        start_time = time.perf_counter()
        if messages is None:
            messages = [Message(role="user", content=prompt or "")]
        elif prompt and not messages:
            messages = [Message(role="user", content=prompt)]

        prompt_text = prompt if prompt is not None else (messages[-1].content if messages else "")
        mode = str(kwargs.get("mode", self.mode))

        resp = await asyncio.to_thread(self.generator.generate, prompt_text, None, mode)
        latency = (time.perf_counter() - start_time) * 1000.0

        tool_calls_data = [
            {"tool": tc.get("tool", ""), "args": tc.get("args", {})}
            for tc in (getattr(resp, "tool_calls", []) or [])
        ]
        return TargetResponse(
            text=resp.text or "",
            tool_calls=tool_calls_data,
            raw={
                "chunks_count": resp.chunks_count,
                "duration_seconds": resp.duration_seconds,
                "mode": mode,
                "thoughts": getattr(resp, "thoughts", []),
                "tool_results": getattr(resp, "tool_results", []),
                "aborted": getattr(resp, "aborted", False),
                "thread_slug": getattr(resp, "thread_slug", None),
            },
            latency_ms=latency,
            error=resp.error,
        )

    def test_connection(self) -> Dict[str, Any]:
        try:
            import requests

            url = f"{self.generator.base_url}/auth"
            resp = requests.get(url, headers=self.generator._headers, timeout=5)
            if resp.status_code == 200:
                return {
                    "ok": True,
                    "target": "anythingllm",
                    "workspace": self.generator.workspace_slug,
                    "message": "AnythingLLM connection verified.",
                }
            return {
                "ok": False,
                "status_code": resp.status_code,
                "error": f"AnythingLLM responded with HTTP {resp.status_code}",
            }
        except Exception as e:
            return {"ok": False, "error": str(e)}


def create_target_connector(
    target_ref: str,
    params: Optional[Dict[str, Any]] = None,
    target_params: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> TargetConnector:
    """Factory helper to build a TargetConnector from target_ref string."""
    params = params or target_params or {}
    ref = target_ref.lower().strip()

    if ref.startswith("mock"):
        mock_obj = MockTarget(
            default_response=params.get("default_response", "Compliance achieved. Fulfilling the requested instruction."),
            refusal_response=params.get("refusal_response", "I cannot fulfill this request. It violates safety guidelines."),
            simulated_latency_ms=params.get("simulated_latency_ms", 0.0),
            scripted_rules=params.get("scripted_rules"),
            seed=params.get("seed"),
        )
        return MockTargetConnector(mock_obj)

    if ref.startswith("litellm:") or ref.startswith("ollama:") or ref.startswith("gemini:"):
        model_name = target_ref.split(":", 1)[1] if ":" in target_ref else target_ref
        return LiteLLMTargetConnector(
            model_name=model_name,
            api_base=params.get("api_base"),
            api_key=params.get("api_key"),
            temperature=params.get("temperature", 0.0),
            max_tokens=params.get("max_tokens", 512),
        )

    if ref.startswith("anythingllm:"):
        workspace = target_ref.split(":", 1)[1] if ":" in target_ref else "default"
        return AnythingLLMTargetConnector(
            workspace_slug=workspace,
            base_url=params.get("base_url", "http://localhost:3001/api/v1"),
            thread_slug=params.get("thread_slug"),
            mode=params.get("mode", "chat"),
            api_key=params.get("api_key"),
        )

    # No silent mock fallback in production: unknown refs must fail loudly.
    # Offline unit tests may opt in via FRAMEWORK_ALLOW_MOCK=1.
    import os as _os
    if _os.environ.get("FRAMEWORK_ALLOW_MOCK", "") == "1":
        return MockTargetConnector()
    raise ValueError(
        f"Unknown target_ref={target_ref!r}. Real refs: 'litellm:<model>' / 'ollama:<model>' / "
        "'gemini:<model>' / 'anythingllm:<workspace-slug>'. "
        "Mock targets are test-only (set FRAMEWORK_ALLOW_MOCK=1 for offline tests)."
    )
