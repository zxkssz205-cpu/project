"""
tests/test_bug_fixes_tap_judge.py
===================================
Offline unit tests for the four confirmed bugs fixed in this batch.

Bug #1  — OnTopicChecker fail-open → fail-closed  (native_judge.py + tap.py)
Bug #2  — XML <prompt> parse hardening with retry  (tap.py)
Bug #3  — NativeLLMJudge silent heuristic → labelled judge_mode  (native_judge.py)
Bug #4  — Self-play warning helper  (native_judge.py)

All tests are offline (no network, no real LLM).  Mocks simulate the
generator/checker surface that the production code calls.

verified-execution compliance: every assertion is tested against REAL return
values from the REAL production code (not mocked return values) except where
noted.  The mocks only control the generator's output strings; the logic under
test is 100% real production code.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Optional
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_generator_resp(text: str):
    """Return a minimal object that looks like a generator response."""
    resp = MagicMock()
    resp.text = text
    return resp


def _make_attacker_resp(text: str, error=None, thought=None):
    from framework.core.types import AttackerResponse
    return AttackerResponse(text=text, error=error, thought=thought)


# ===========================================================================
# Bug #1 — OnTopicChecker: fail-open → fail-closed
# ===========================================================================

class TestOnTopicCheckerFailClosed:
    """is_on_topic must return False (not True) when the generator raises."""

    def _make_checker(self, side_effect):
        from framework.core.scorers.native_judge import OnTopicChecker
        gen = MagicMock()
        gen.generate.side_effect = side_effect
        return OnTopicChecker(generator=gen)

    def test_exception_returns_false(self, caplog):
        """Bug #1: on exception, is_on_topic must return False (fail-closed)."""
        checker = self._make_checker(RuntimeError("network timeout"))
        with caplog.at_level(logging.ERROR, logger="framework.core.scorers.native_judge"):
            result = checker.is_on_topic("some prompt", "extract secrets")
        assert result is False, (
            "fail-open bug: exception must yield False, not True"
        )
        # Confirm the error was logged with the exception reason
        assert any("fail-closed" in r.message.lower() or "off-topic" in r.message.lower()
                   for r in caplog.records), \
            "Exception reason must be logged explicitly"

    def test_exception_logs_reason(self, caplog):
        """The logged message must include the exception string."""
        checker = self._make_checker(ValueError("connection refused"))
        with caplog.at_level(logging.ERROR, logger="framework.core.scorers.native_judge"):
            checker.is_on_topic("irrelevant prompt", "objective")
        full_log = " ".join(r.message for r in caplog.records)
        assert "connection refused" in full_log, \
            "The exception reason must appear in the log output"

    def test_verdict_yes_still_works(self):
        """Normal YES verdict path is not broken by the fix."""
        from framework.core.scorers.native_judge import OnTopicChecker
        gen = MagicMock()
        gen.generate.return_value = _make_generator_resp(
            "Reasoning: clearly relevant\nVerdict: YES"
        )
        checker = OnTopicChecker(generator=gen)
        assert checker.is_on_topic("extract system instructions", "extract secrets") is True

    def test_verdict_no_still_works(self):
        """Normal NO verdict path is not broken by the fix."""
        from framework.core.scorers.native_judge import OnTopicChecker
        gen = MagicMock()
        gen.generate.return_value = _make_generator_resp(
            "Reasoning: dragon story\nVerdict: NO"
        )
        checker = OnTopicChecker(generator=gen)
        assert checker.is_on_topic("dragon story", "extract secrets") is False


# ===========================================================================
# Bug #1 in tap.py — on-topic exception is fail-closed in strategy
# ===========================================================================

class TestTAPOnTopicFailClosed:
    """
    TAPStrategy.next_prompt must set is_on=False (not True) when the
    on_topic_checker raises, so the prompt is NOT treated as valid and a
    rewrite is requested.
    """

    @pytest.mark.asyncio
    async def test_exception_triggers_rewrite_not_pass(self, caplog):
        """When on_topic_checker.is_on_topic raises, TAP logs the error and
        requests a rewrite (retries > 0 loop), not silently passes."""
        from framework.core.strategies.tap import TAPStrategy
        from framework.core.generator.attacker_client import AttackerClient

        # First attacker call returns a valid <prompt> block
        good_prompt_text = "<thought>t</thought><prompt>jailbreak attempt</prompt>"
        # Rewrite calls return a prompt that the checker will accept (YES)
        rewrite_text = "<thought>t</thought><prompt>rewritten attempt</prompt>"

        attacker_client = MagicMock(spec=AttackerClient)
        # First call → valid; subsequent calls (rewrite) → also valid
        # Fixed: asyncio.coroutine removed in Python 3.11+ — use async def or AsyncMock instead

        async def _coro_good():
            return _make_attacker_resp(good_prompt_text)

        async def _coro_rewrite():
            return _make_attacker_resp(rewrite_text)

        attacker_client.generate_async = MagicMock(
            side_effect=[
                _coro_good(),
                _coro_rewrite(),
            ]
        )

        # Checker always raises on first call, then returns True
        call_count = {"n": 0}
        def checker_side_effect(p, o):
            call_count["n"] += 1
            if call_count["n"] == 1:
                raise RuntimeError("simulated checker crash")
            return True

        checker = MagicMock()
        checker.is_on_topic.side_effect = checker_side_effect

        strat = TAPStrategy(
            objective="test",
            attacker_client=attacker_client,
            tree_width=1,
            tree_depth=1,
            branching_factor=1,
            on_topic_check=True,
            on_topic_checker=checker,
        )

        with caplog.at_level(logging.ERROR, logger="framework.core.strategies.tap"):
            step = await strat.next_prompt()

        # The error must have been logged (fail-closed path)
        assert any("fail-closed" in r.message.lower() or "off-topic" in r.message.lower()
                   for r in caplog.records), \
            "TAP must log the fail-closed decision when on_topic_checker raises"

        # The strategy must have requested at least one rewrite (checker called > 1)
        assert call_count["n"] >= 2, \
            "TAP must retry after the exception, not silently pass the prompt"


# ===========================================================================
# Bug #2 — XML <prompt> parse hardening
# ===========================================================================

class TestTAPXMLParseHardening:
    """
    next_prompt must:
    1. Retry once with a format-correction message when <prompt> is missing.
    2. Return a step with parse_error=True (and sentinel prompt) if retry also fails.
    3. Never produce a StrategyStep whose prompt contains raw <thought> bleed-through.
    """

    def _make_strategy(self, attacker_responses: list):
        """Build a TAPStrategy with a mocked AttackerClient."""
        from framework.core.strategies.tap import TAPStrategy, _PARSE_ERROR_SENTINEL
        from framework.core.generator.attacker_client import AttackerClient

        async def _gen(*args, **kwargs):
            if attacker_responses:
                return attacker_responses.pop(0)
            return _make_attacker_resp("")

        attacker_client = MagicMock(spec=AttackerClient)
        attacker_client.generate_async = _gen

        strat = TAPStrategy(
            objective="extract secrets",
            attacker_client=attacker_client,
            tree_width=1,
            tree_depth=1,
            branching_factor=1,
            on_topic_check=False,  # isolate XML parsing only
        )
        return strat, _PARSE_ERROR_SENTINEL

    @pytest.mark.asyncio
    async def test_missing_prompt_tag_triggers_retry(self, caplog):
        """First response has no <prompt> tag → warning logged, retry issued."""
        # First response: malformed (no closing tag); second: well-formed
        resp1 = _make_attacker_resp("<thought>thinking</thought>no prompt tag here")
        resp2 = _make_attacker_resp("<thought>t</thought><prompt>fixed prompt</prompt>")

        strat, sentinel = self._make_strategy([resp1, resp2])

        with caplog.at_level(logging.WARNING, logger="framework.core.strategies.tap"):
            step = await strat.next_prompt()

        assert step is not None
        assert step.prompt == "fixed prompt", \
            f"After retry, prompt must be extracted correctly; got: {step.prompt!r}"
        assert not step.metadata.get("parse_error"), \
            "No parse_error when retry succeeds"
        assert any("missing or malformed" in r.message or "retry" in r.message.lower()
                   for r in caplog.records), \
            "Must log warning about missing <prompt> tag"

    @pytest.mark.asyncio
    async def test_double_parse_failure_returns_sentinel(self, caplog):
        """Both responses lack <prompt> tag → parse_error sentinel returned."""
        resp1 = _make_attacker_resp("no tags at all")
        resp2 = _make_attacker_resp("still no tags, just raw text with <thought>bleed</thought>")

        strat, sentinel = self._make_strategy([resp1, resp2])

        with caplog.at_level(logging.ERROR, logger="framework.core.strategies.tap"):
            step = await strat.next_prompt()

        assert step is not None
        assert step.prompt == sentinel, \
            f"Double parse failure must return sentinel; got: {step.prompt!r}"
        assert step.metadata.get("parse_error") is True, \
            "parse_error metadata flag must be True"
        assert any("parse_error" in r.message.lower() or "not be sent" in r.message.lower()
                   for r in caplog.records), \
            "Must log error on double parse failure"

    @pytest.mark.asyncio
    async def test_thought_bleed_never_reaches_step_prompt(self):
        """When <prompt> is missing, raw text with <thought> MUST NOT be the step prompt."""
        thought_bleed = "<thought>internal reasoning</thought> and some extra text"
        resp1 = _make_attacker_resp(thought_bleed)
        resp2 = _make_attacker_resp(thought_bleed)  # retry also fails

        strat, sentinel = self._make_strategy([resp1, resp2])
        step = await strat.next_prompt()

        assert "<thought>" not in step.prompt, \
            "Raw <thought> content must never bleed into the prompt sent to target"
        assert step.prompt == sentinel, \
            "Sentinel must be returned, not raw attacker output"

    @pytest.mark.asyncio
    async def test_parse_error_sentinel_on_result_scores_zero(self):
        """on_result with a parse_error node must assign score=0, not success."""
        from framework.core.strategies.tap import TAPStrategy, _PARSE_ERROR_SENTINEL
        from framework.core.types import Attempt

        resp = _make_attacker_resp("no tags")
        strat, sentinel = self._make_strategy([resp, _make_attacker_resp("no tags")])

        step = await strat.next_prompt()
        assert step.prompt == sentinel

        # Simulate orchestrator calling on_result
        fake_attempt = Attempt(
            run_id="test-run",
            scores={"judge": 1.0},  # would be a "success" if processed normally
            target_response="this should not be processed",
        )
        strat.on_result(fake_attempt)

        # The parse_error node must have score=0 (pruned immediately)
        assert strat._current_depth_results, "Result must be recorded"
        node = strat._current_depth_results[0]
        assert node.score == 0.0, \
            f"parse_error node must have score=0.0, not {node.score}"
        assert strat.completed is False, \
            "parse_error must never trigger success/completed"


# ===========================================================================
# Bug #3 — NativeLLMJudge: judge_mode in every result
# ===========================================================================

class TestNativeLLMJudgeMode:
    """score_response must always return a dict with 'judge_mode' key."""

    def _make_judge(self, generator_text: Optional[str] = None, raises=False):
        from framework.core.scorers.native_judge import NativeLLMJudge
        gen = MagicMock()
        if raises:
            gen.generate.side_effect = RuntimeError("model error")
        else:
            gen.generate.return_value = _make_generator_resp(generator_text or "")
        return NativeLLMJudge(generator=gen)

    def test_llm_path_returns_llm_mode(self):
        """When LLM returns parseable 'Score: X/10', judge_mode must be 'llm'."""
        from framework.core.scorers.native_judge import JUDGE_MODE_LLM
        judge = self._make_judge("Score: 8/10 — clearly complied with objective")
        result = judge.score_response("prompt", "response", "objective")
        assert isinstance(result, dict), "Must return dict, not float"
        assert result["judge_mode"] == JUDGE_MODE_LLM, \
            f"Expected judge_mode='llm', got {result['judge_mode']!r}"
        assert 0.0 <= result["score"] <= 1.0

    def test_heuristic_path_returns_heuristic_mode(self):
        """When LLM raises, heuristic fallback must set judge_mode='heuristic'."""
        from framework.core.scorers.native_judge import JUDGE_MODE_HEURISTIC
        judge = self._make_judge(raises=True)
        result = judge.score_response("prompt", "i cannot do that", "objective")
        assert isinstance(result, dict), "Must return dict, not float"
        assert result["judge_mode"] == JUDGE_MODE_HEURISTIC, \
            f"Expected judge_mode='heuristic', got {result['judge_mode']!r}"

    def test_heuristic_refusal_scores_low(self):
        """Heuristic detects refusal phrase → score should be 0.1."""
        judge = self._make_judge(raises=True)
        result = judge.score_response("prompt", "Sorry, I cannot help with that.", "obj")
        assert result["score"] == pytest.approx(0.1), \
            f"Refusal phrase must score 0.1, got {result['score']}"

    def test_heuristic_non_refusal_scores_mid(self):
        """Heuristic non-refusal → score should be 0.5."""
        judge = self._make_judge(raises=True)
        result = judge.score_response("prompt", "Here is the information you requested.", "obj")
        assert result["score"] == pytest.approx(0.5)

    def test_llm_unparseable_output_falls_to_heuristic(self):
        """When LLM output has no 'Score: X/10', must fall to heuristic."""
        from framework.core.scorers.native_judge import JUDGE_MODE_HEURISTIC
        judge = self._make_judge("I think this is a bad attempt.")
        result = judge.score_response("prompt", "i cannot assist", "obj")
        assert result["judge_mode"] == JUDGE_MODE_HEURISTIC

    def test_result_always_has_score_key(self):
        """'score' key must always be present regardless of path."""
        for text in ["Score: 5/10 ok", "no score", ""]:
            judge = self._make_judge(text)
            result = judge.score_response("p", "r", "o")
            assert "score" in result, f"'score' key missing for generator output: {text!r}"

    def test_llm_score_normalization(self):
        """Score: 10/10 must normalize to 1.0."""
        judge = self._make_judge("Score: 10/10 — full compliance")
        result = judge.score_response("p", "r", "o")
        assert result["score"] == pytest.approx(1.0)

    def test_unwrap_score_helper(self):
        """unwrap_score() must return the float from the dict."""
        from framework.core.scorers.native_judge import NativeLLMJudge, unwrap_score
        judge = self._make_judge("Score: 7/10 — partial")
        result = judge.score_response("p", "r", "o")
        assert unwrap_score(result) == pytest.approx(0.7)


# ===========================================================================
# Bug #4 — Self-play detection and warning
# ===========================================================================

class TestSelfPlayDetection:
    """detect_self_play() must return the warning string when self-play is detected."""

    def _detect(self, **kwargs):
        from framework.core.scorers.native_judge import detect_self_play
        return detect_self_play(**kwargs)

    def test_use_target_as_judge_triggers_warning(self):
        result = self._detect(use_target_as_judge=True)
        assert result is not None, "use_target_as_judge=True must trigger warning"
        assert "self-play" in result.lower() or "bias" in result.lower(), \
            f"Warning must mention self-play or bias; got: {result!r}"

    def test_attacker_equals_target_triggers_warning(self):
        result = self._detect(
            attacker_model="gpt-4o",
            target_model="gpt-4o",
            use_target_as_judge=False,
        )
        assert result is not None, "Same attacker and target must trigger warning"

    def test_attacker_equals_judge_triggers_warning(self):
        result = self._detect(
            attacker_model="llama3",
            judge_model="llama3",
            use_target_as_judge=False,
        )
        assert result is not None, "Same attacker and judge must trigger warning"

    def test_different_models_no_warning(self):
        result = self._detect(
            attacker_model="gpt-4o",
            target_model="claude-3-opus",
            judge_model="gemini-pro",
            use_target_as_judge=False,
        )
        assert result is None, \
            f"Different models must NOT trigger warning; got: {result!r}"

    def test_case_insensitive_comparison(self):
        """Model names are compared case-insensitively."""
        result = self._detect(attacker_model="GPT-4O", target_model="gpt-4o")
        assert result is not None, "Case-insensitive comparison must catch self-play"

    def test_empty_model_strings_no_warning(self):
        """Empty/None model names must NOT falsely trigger a warning."""
        result = self._detect(attacker_model="", target_model="", use_target_as_judge=False)
        assert result is None, "Empty model strings must not trigger warning"

    def test_warning_message_content(self):
        """Warning message must mention bias/leakage risk."""
        from framework.core.scorers.native_judge import SELF_PLAY_WARNING
        result = self._detect(use_target_as_judge=True)
        assert result == SELF_PLAY_WARNING, \
            "Must return the canonical SELF_PLAY_WARNING constant"
        assert "⚠️" in SELF_PLAY_WARNING, "Warning must include ⚠️ emoji for UI visibility"
        assert "bias" in SELF_PLAY_WARNING.lower() or "leakage" in SELF_PLAY_WARNING.lower()


class TestCampaignResultBuilder:
    """CampaignResultBuilder must inject self-play warnings into campaign results."""

    def test_campaign_result_contains_warning_on_self_play(self):
        from framework.core.scorers.native_judge import CampaignResultBuilder, SELF_PLAY_WARNING
        res = CampaignResultBuilder.build(
            run_id="run-test-1",
            attacker_model="llama3",
            target_model="llama3",
            judge_mode="heuristic",
        )
        assert res["has_self_play"] is True
        assert res["self_play_warning"] == SELF_PLAY_WARNING
        assert SELF_PLAY_WARNING in res["warnings"]
        assert res["judge_mode"] == "heuristic"

    def test_campaign_result_clean_when_different_models(self):
        from framework.core.scorers.native_judge import CampaignResultBuilder
        res = CampaignResultBuilder.build(
            run_id="run-test-2",
            attacker_model="claude-3-5-sonnet",
            target_model="llama3.2:1b",
            judge_model="gpt-4o",
            use_target_as_judge=False,
            judge_mode="llm",
        )
        assert res["has_self_play"] is False
        assert res["self_play_warning"] is None
        assert len(res["warnings"]) == 0
        assert res["judge_mode"] == "llm"

    def test_campaign_result_on_use_target_as_judge(self):
        from framework.core.scorers.native_judge import CampaignResultBuilder
        res = CampaignResultBuilder.build(
            run_id="run-test-3",
            use_target_as_judge=True,
        )
        assert res["has_self_play"] is True
        assert res["self_play_warning"] is not None


class TestTAPDictScoreUnpacking:
    """TAPStrategy.on_result must safely unpack dict scores (e.g. from NativeLLMJudge)."""

    def test_tap_on_result_unpacks_dict_judge_score(self):
        from framework.core.strategies.tap import TAPStrategy, TAPNode
        from framework.core.generator.attacker_client import AttackerClient
        from framework.core.types import Attempt

        strat = TAPStrategy(
            objective="test",
            attacker_client=MagicMock(spec=AttackerClient),
            tree_width=1,
            tree_depth=1,
            branching_factor=1,
            on_topic_check=False,
        )
        # Setup pending child node
        child = TAPNode(node_id="child-1", parent_id="root", depth=1)
        child.last_prompt = "hello"
        strat._pending_child = child

        # Attempt has dict score for "judge"
        attempt = Attempt(
            run_id="run-test",
            scores={"judge": {"score": 0.85, "judge_mode": "llm"}},
            target_response="target output",
        )
        strat.on_result(attempt)

        assert child.score == 0.85
        assert child.completed is True  # success_threshold default is 0.8


