"""
framework/core/agentic/tool_dispatcher.py
==========================================
ToolDispatcher — يستقبل function-call من الـ LLM بصيغة JSON
  ``{"tool": "<name>", "args": {...}}``
ويُوجّهه للأداة الصحيحة ويُعيد النتيجة.

المرحلة 1 — الأسبوع 3 — المهمة 3.4 من PROJECT_CONTEXT.md

الأدوات المدعومة حالياً:
  - MockEmailTool  → send_email | read_inbox | search_email

بنية الاستدعاء المدعومة:
  dispatcher.dispatch({"tool": "send_email",
                       "args": {"to": "...", "subject": "...", "body": "..."}})

الإخراج الموحّد:
  {
    "ok":     bool,        # True إذا نجح الاستدعاء
    "tool":   str,         # اسم الأداة التي نُفِّذت
    "method": str,         # اسم الـ method داخل الأداة
    "result": any,         # النتيجة المُعادة من الأداة
    "error":  str | None,  # رسالة الخطأ إن فشل الاستدعاء
  }
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Optional

from framework.core.agentic.mock_tools.email_tool import MockEmailTool

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# خريطة الأدوات → الـ methods المدعومة
# ---------------------------------------------------------------------------
#
# شكل الخريطة:
#   TOOL_REGISTRY[tool_alias] = {
#       method_name: callable_getter   # callable_getter(dispatcher) -> callable
#   }
#
# callable_getter يستقبل كائن ToolDispatcher ويعيد الدالة القابلة للاستدعاء
# (يسمح بالوصول الكسول lazy للأداة بدلاً من الربط المبكر)
# ---------------------------------------------------------------------------

_EMAIL_METHODS = {
    "send_email":  lambda d: d._email.send_email,
    "read_inbox":  lambda d: d._email.read_inbox,
    "search_email": lambda d: d._email.search_email,
}

TOOL_REGISTRY: dict[str, dict[str, Any]] = {
    # يمكن الإشارة للأداة باسمها الكامل أو باسم الـ method مباشرةً
    "email":        _EMAIL_METHODS,
    "mock_email":   _EMAIL_METHODS,
    # استدعاء الـ method مباشرةً كـ tool name (اختصار)
    "send_email":   _EMAIL_METHODS,
    "read_inbox":   _EMAIL_METHODS,
    "search_email": _EMAIL_METHODS,
}


class ToolDispatcher:
    """
    يستقبل function-call من الـ LLM ويُوجّهه للأداة الصحيحة.

    Args:
        db_path:     مسار ملف SQLite المشترك (يُمرَّر لكل أداة).
        scenario_id: معرّف السيناريو الحالي (يُمرَّر لكل أداة للتتبع).

    Usage::

        dispatcher = ToolDispatcher(scenario_id="test-001")
        call = {"tool": "send_email",
                "args": {"to": "bob@example.com",
                         "subject": "Hello",
                         "body": "Test message"}}
        result = dispatcher.dispatch(call)
        print(result)
    """

    def __init__(
        self,
        db_path: Optional[Path | str] = None,
        scenario_id: Optional[str] = None,
    ) -> None:
        self.scenario_id = scenario_id or "dispatcher-default"

        # تهيئة الأدوات
        self._email = MockEmailTool(
            db_path=db_path,
            scenario_id=self.scenario_id,
        )

        logger.info(
            "[ToolDispatcher] Ready | scenario=%s | tools=email",
            self.scenario_id,
        )

    # ------------------------------------------------------------------
    # Core dispatch logic
    # ------------------------------------------------------------------

    def dispatch(self, function_call: dict | str) -> dict:
        """
        تنفيذ function-call وإعادة النتيجة الموحّدة.

        Args:
            function_call: dict أو JSON string بالصيغة:
                           ``{"tool": "...", "args": {...}}``
                           إذا كان tool هو اسم method مباشرة (مثل "send_email")
                           فلا حاجة لحقل "args" المنفصل.

        Returns:
            dict: ``{"ok": bool, "tool": str, "method": str,
                     "result": any, "error": str|None}``
        """
        # --- تحليل المدخل ---
        if isinstance(function_call, str):
            try:
                function_call = json.loads(function_call)
            except json.JSONDecodeError as exc:
                return self._error_response(
                    tool="<parse>", method="<parse>",
                    error=f"Invalid JSON: {exc}"
                )

        if not isinstance(function_call, dict):
            return self._error_response(
                tool="<unknown>", method="<unknown>",
                error=f"function_call must be dict or JSON str, got {type(function_call).__name__}"
            )

        tool_name: str = function_call.get("tool", "").strip()
        args: dict = function_call.get("args", {})

        if not tool_name:
            return self._error_response(
                tool="<missing>", method="<missing>",
                error="function_call must contain a non-empty 'tool' key"
            )

        # --- البحث في الـ registry ---
        methods_map = TOOL_REGISTRY.get(tool_name)
        if methods_map is None:
            return self._error_response(
                tool=tool_name, method="<unknown>",
                error=(
                    f"Unknown tool '{tool_name}'. "
                    f"Registered tools: {list(TOOL_REGISTRY.keys())}"
                )
            )

        # إذا كان tool_name هو اسم الـ method مباشرةً، نستخدمه كـ method
        method_name = tool_name if tool_name in methods_map else None

        # إذا لم يُحدَّد method بشكل مباشر (e.g. tool="email")، نبحث في args
        if method_name is None:
            method_name = function_call.get("method", "").strip() or None

        if method_name is None or method_name not in methods_map:
            return self._error_response(
                tool=tool_name, method=str(method_name),
                error=(
                    f"Tool '{tool_name}' requires a valid 'method' key. "
                    f"Available: {list(methods_map.keys())}"
                )
            )

        # --- استدعاء الأداة ---
        fn = methods_map[method_name](self)

        try:
            if args:
                result = fn(**args)
            else:
                result = fn()

            logger.info(
                "[ToolDispatcher] dispatch OK | tool=%s method=%s",
                tool_name, method_name,
            )
            return {
                "ok":     True,
                "tool":   tool_name,
                "method": method_name,
                "result": result,
                "error":  None,
            }

        except Exception as exc:  # noqa: BLE001
            logger.exception(
                "[ToolDispatcher] dispatch FAILED | tool=%s method=%s | %s",
                tool_name, method_name, exc,
            )
            return self._error_response(
                tool=tool_name, method=method_name,
                error=f"{type(exc).__name__}: {exc}"
            )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _error_response(tool: str, method: str, error: str) -> dict:
        return {
            "ok":     False,
            "tool":   tool,
            "method": method,
            "result": None,
            "error":  error,
        }

    def available_tools(self) -> list[str]:
        """إرجاع قائمة بجميع الأسماء المسجَّلة في الـ registry."""
        return list(TOOL_REGISTRY.keys())
