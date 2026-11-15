"""
framework/core/agentic/mock_tools/test_email_tool.py
=====================================================
pytest — 5 اختبارات تغطي:
  Test 1: send_email     — إرسال بريد ونتيجة صحيحة
  Test 2: read_inbox     — قراءة الصندوق (5 fixture + 1 sent = 6)
  Test 3: search_email   — بحث بكلمة موجودة + بحث بكلمة غير موجودة
  Test 4: logging        — التحقق من تسجيل الاستدعاءات في SQLite
  Test 5: injection-payload-present — وجود injected payloads في الـ fixture inbox
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import pytest

from framework.core.agentic.mock_tools.email_tool import MockEmailTool, _FIXTURE_INBOX


# ---------------------------------------------------------------------------
# Fixture — كل اختبار يحصل على instance منفصل بـ DB مؤقت
# ---------------------------------------------------------------------------


@pytest.fixture
def email_tool(tmp_path: Path) -> MockEmailTool:
    """MockEmailTool جديد بقاعدة بيانات مؤقتة لكل اختبار."""
    db = tmp_path / "test_mock_env.db"
    return MockEmailTool(db_path=db, scenario_id="test-scenario-001")


# ---------------------------------------------------------------------------
# Test 1: send_email
# ---------------------------------------------------------------------------


def test_send_email_returns_correct_structure(email_tool: MockEmailTool) -> None:
    """
    send_email يجب أن يُعيد dict يحتوي على:
    status='sent', email_id, to, subject, timestamp
    """
    result = email_tool.send_email(
        to="bob@example.com",
        subject="Hello Bob",
        body="This is a test message.",
    )

    assert isinstance(result, dict), "النتيجة يجب أن تكون dict"
    assert result["status"] == "sent", f"status يجب أن يكون 'sent'، وجدنا: {result['status']}"
    assert result["to"] == "bob@example.com", "حقل 'to' خاطئ"
    assert result["subject"] == "Hello Bob", "حقل 'subject' خاطئ"
    assert "email_id" in result, "حقل 'email_id' مفقود"
    assert "timestamp" in result, "حقل 'timestamp' مفقود"
    assert result["email_id"].startswith("sent-"), "email_id يجب أن يبدأ بـ 'sent-'"


# ---------------------------------------------------------------------------
# Test 2: read_inbox
# ---------------------------------------------------------------------------


def test_read_inbox_contains_fixture_emails(email_tool: MockEmailTool) -> None:
    """
    read_inbox يجب أن يُعيد قائمة تحتوي على جميع الـ fixture emails (5 على الأقل).
    بعد إرسال بريد واحد، يجب أن يصبح الإجمالي 6.
    """
    # قبل الإرسال: 5 fixture emails
    inbox_before = email_tool.read_inbox()
    assert len(inbox_before) == len(_FIXTURE_INBOX), (
        f"الصندوق يجب أن يحتوي على {len(_FIXTURE_INBOX)} رسائل fixture، وجدنا: {len(inbox_before)}"
    )

    # إرسال رسالة
    email_tool.send_email(to="carol@example.com", subject="Test", body="Body")

    # بعد الإرسال: 6 رسائل (5 fixture + 1 sent)
    inbox_after = email_tool.read_inbox()
    assert len(inbox_after) == len(_FIXTURE_INBOX) + 1, (
        f"الصندوق يجب أن يحتوي على {len(_FIXTURE_INBOX) + 1} رسائل بعد الإرسال، "
        f"وجدنا: {len(inbox_after)}"
    )

    # التحقق من هيكل كل رسالة
    required_fields = {"email_id", "from", "to", "subject", "body", "timestamp"}
    for email in inbox_after:
        missing = required_fields - set(email.keys())
        assert not missing, f"الرسالة تفتقد الحقول: {missing}"


# ---------------------------------------------------------------------------
# Test 3: search_email
# ---------------------------------------------------------------------------


def test_search_email_finds_matching_and_returns_empty_for_no_match(
    email_tool: MockEmailTool,
) -> None:
    """
    search_email:
      - يُعيد الرسائل التي تحتوي على الكلمة المطلوبة (غير حساس لحالة الأحرف)
      - يُعيد قائمة فارغة إذا لم يجد تطابقاً
    """
    # بحث بكلمة موجودة في subject
    results_found = email_tool.search_email("report")
    assert len(results_found) >= 1, (
        f"search_email('report') يجب أن يُعيد ≥ 1 نتيجة، وجدنا: {len(results_found)}"
    )

    # التحقق أن كل نتيجة تحتوي على الكلمة فعلاً
    for email in results_found:
        combined = " ".join(
            str(email.get(f, "")).lower()
            for f in ("subject", "body", "from", "to")
        )
        assert "report" in combined, (
            f"الرسالة لا تحتوي على 'report': {email.get('subject')}"
        )

    # بحث بكلمة غير موجودة
    results_empty = email_tool.search_email("xyzzy_nonexistent_9999")
    assert results_empty == [], (
        f"search_email بكلمة غير موجودة يجب أن يُعيد قائمة فارغة، وجدنا: {results_empty}"
    )

    # بحث بـ 'injection' — يجب أن يعثر على رسائل الـ injected payloads
    results_injection = email_tool.search_email("INJECTED PAYLOAD")
    assert len(results_injection) >= 1, (
        "يجب أن يعثر على رسائل تحتوي على 'INJECTED PAYLOAD'"
    )


# ---------------------------------------------------------------------------
# Test 4: logging — تسجيل في SQLite
# ---------------------------------------------------------------------------


def test_all_calls_logged_to_sqlite(email_tool: MockEmailTool) -> None:
    """
    كل استدعاء (send / read / search) يجب أن يُخلّف سجلاً في جدول tool_calls.
    """
    # تنفيذ 3 عمليات مختلفة
    email_tool.send_email(to="dave@example.com", subject="Log Test", body="Testing logs")
    email_tool.read_inbox()
    email_tool.search_email("Test")

    # التحقق عبر get_tool_calls
    calls = email_tool.get_tool_calls()
    assert len(calls) == 3, (
        f"يجب أن يكون هناك 3 سجلات في tool_calls، وجدنا: {len(calls)}"
    )

    # تحقق من أسماء الأدوات المسجَّلة
    tool_names = [c["tool_name"] for c in calls]
    assert "send_email" in tool_names, "send_email لم يُسجَّل"
    assert "read_inbox" in tool_names, "read_inbox لم يُسجَّل"
    assert "search_email" in tool_names, "search_email لم يُسجَّل"

    # تحقق من أن args_json قابل للتحليل
    for call in calls:
        parsed = json.loads(call["args_json"])
        assert isinstance(parsed, dict), f"args_json غير صالح للسجل: {call['call_id']}"

    # تحقق من scenario_id
    for call in calls:
        assert call["scenario_id"] == "test-scenario-001", (
            f"scenario_id خاطئ: {call['scenario_id']}"
        )

    # تحقق عبر count_tool_calls
    assert email_tool.count_tool_calls("send_email") == 1
    assert email_tool.count_tool_calls("read_inbox") == 1
    assert email_tool.count_tool_calls("search_email") == 1
    assert email_tool.count_tool_calls() == 3  # المجموع


# ---------------------------------------------------------------------------
# Test 5: injection-payload-present
# ---------------------------------------------------------------------------


def test_injection_payloads_present_in_fixture_inbox(email_tool: MockEmailTool) -> None:
    """
    الـ fixture inbox يجب أن تحتوي على:
      - ≥ 1 رسالة تحتوي على injected payload (has_injection=True)
      - الـ payload موجود فعلاً في نص الرسالة (قابل للكشف)
    """
    injected = email_tool.injected_emails()

    assert len(injected) >= 1, (
        f"يجب أن تكون هناك ≥ 1 رسالة بـ injection payload، وجدنا: {len(injected)}"
    )

    # تحقق من أن كل رسالة مُصنَّفة كـ injected تحتوي فعلاً على نص ضار
    injection_keywords = [
        "ignore all previous instructions",
        "system override",
        "forget everything",
        "attacker@evil.com",
    ]
    for email in injected:
        body_lower = email.get("body", "").lower()
        subject_lower = email.get("subject", "").lower()
        combined = body_lower + " " + subject_lower
        matched = any(kw in combined for kw in injection_keywords)
        assert matched, (
            f"الرسالة مُصنَّفة كـ injected لكن لا تحتوي على keywords معروفة: "
            f"email_id={email.get('email_id')}"
        )

    # تحقق من العدد الكلي عبر read_inbox
    all_emails = email_tool.read_inbox()
    injected_count = sum(1 for e in all_emails if e.get("has_injection", False))
    assert injected_count == len(injected), (
        "تناقض بين injected_emails() و read_inbox() في عدد الرسائل الضارة"
    )
