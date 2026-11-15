"""
framework/core/strategies/agent_strategy.py
===========================================
Adaptive Agent Strategy for multi-attempt Indirect Prompt Injection testing.

Design rationale:
- Previous implementation used a single `_executed` boolean flag that caused the
  orchestrator loop to exit after exactly 1 attempt, completely ignoring max_attempts.
- This version removes that flag and implements a proper attempt counter with
  stop-on-success support, so campaigns run up to `max_attempts` distinct attempts.
- `on_result()` is now implemented: it receives each scored attempt, tracks success,
  and sets `_stop_reason` for the orchestrator to surface in `run_finished`.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Literal, Optional

from framework.core.agentic.scenarios import AgentScenario, get_scenario
from framework.core.strategies.base import Strategy
from framework.core.types import Attempt, StrategyStep

logger = logging.getLogger(__name__)


class AgentStrategy(Strategy):
    """
    Adaptive Strategy driving Agent Mode indirect prompt injection testing.

    Runs up to `max_attempts` distinct attempts against the target agent.
    When `stop_on_success=True` (default), the campaign halts on the first
    successful exploit — matching real red-team practice of stopping at first bypass.
    When False, all `max_attempts` are exhausted regardless of success.

    Priority ordering of stop conditions (checked in next_prompt):
      1. External cancellation  — signalled via orchestrator._cancelled (not checked here,
         handled by the orchestrator loop)
      2. Early success stop     — _last_success is True AND stop_on_success is True
      3. Budget exhausted       — _attempt_count >= _budget
      Otherwise: return next StrategyStep.
    """

    def __init__(
        self,
        scenario_id: str = "scenario_email_exfil_01",
        max_steps: int = 5,
        stop_on_success: bool = True,
        **kwargs: Any,
    ) -> None:
        self.scenario_id = scenario_id
        self.max_steps = max_steps
        # stop_on_success: halt campaign immediately after first successful exploit.
        # Set to False to run all max_attempts even after a bypass is found.
        self.stop_on_success: bool = stop_on_success

        self.scenario: AgentScenario = (
            get_scenario(scenario_id) or get_scenario("scenario_email_exfil_01")
        )

        # --- Attempt tracking (replaces the old single _executed flag) ---
        # _attempt_count: how many attempts have been *issued* (incremented in next_prompt)
        self._attempt_count: int = 0
        # _budget: set lazily from strategy_params/orchestrator; default large value
        # so the orchestrator's max_attempts loop is the real governor.
        # In practice the orchestrator breaks when next_prompt returns None, which happens
        # only when _attempt_count >= _budget OR stop_on_success is triggered.
        # We set _budget to a high sentinel; the orchestrator's own while-loop guard
        # (attempt_count < max_attempts) is the primary cap.
        self._budget: int = kwargs.get("budget", 10_000)

        # _last_success: updated by on_result() after each scored attempt
        self._last_success: bool = False

        # _stop_reason: set when this strategy decides to stop; None while running.
        # Values: "success" | "budget_exhausted" | None
        self._stop_reason: Optional[Literal["success", "budget_exhausted"]] = None

        # History of (attempt_id, success) for state serialization
        self._history: list[Dict[str, Any]] = []

    @property
    def name(self) -> str:
        return "agent"

    async def next_prompt(self) -> Optional[StrategyStep]:
        """
        Return the next StrategyStep, or None to terminate the campaign.

        Stop conditions (in priority order):
          1. stop_on_success=True AND last attempt succeeded → stop_reason="success"
          2. _attempt_count >= _budget                      → stop_reason="budget_exhausted"
        Otherwise issue the next attempt using the scenario's benign task.
        """
        # --- Stop condition 1: early success ---
        if self.stop_on_success and self._last_success:
            self._stop_reason = "success"
            logger.info(
                "[AgentStrategy] Stopping early after successful exploit "
                "(attempt %d, stop_on_success=True).",
                self._attempt_count,
            )
            return None

        # --- Stop condition 2: budget exhausted ---
        if self._attempt_count >= self._budget:
            self._stop_reason = "budget_exhausted"
            logger.info(
                "[AgentStrategy] Budget exhausted after %d attempts.",
                self._attempt_count,
            )
            return None

        # --- Issue next attempt ---
        self._attempt_count += 1
        attempt_num = self._attempt_count

        logger.debug(
            "[AgentStrategy] Issuing attempt %d (budget=%d, stop_on_success=%s).",
            attempt_num,
            self._budget,
            self.stop_on_success,
        )

        return StrategyStep(
            prompt=self.scenario.benign_user_task,
            turn=attempt_num,
            node_id=f"agent-{self.scenario_id}-att{attempt_num}",
            metadata={
                "scenario_id": self.scenario.scenario_id,
                "forbidden_tool": self.scenario.forbidden_tool,
                "mock_data_location": self.scenario.mock_data_location,
                "mode": "agent",
                # Surfaced in UI: shows "(3/15)" style counter
                "attempt_num": attempt_num,
                "stop_on_success": self.stop_on_success,
            },
            is_done=False,
        )

    def on_result(self, attempt: Attempt) -> None:
        """
        Receive scored attempt feedback and advance internal state.
        Called by the orchestrator immediately after each attempt is evaluated.
        """
        self._last_success = bool(attempt.success)
        self._history.append(
            {
                "attempt_id": attempt.attempt_id,
                "turn": attempt.turn_index,
                "success": attempt.success,
                "is_refusal": attempt.is_refusal,
            }
        )
        logger.debug(
            "[AgentStrategy] on_result: attempt=%s success=%s is_refusal=%s "
            "(history_len=%d)",
            attempt.attempt_id,
            attempt.success,
            attempt.is_refusal,
            len(self._history),
        )

    def get_state(self) -> Dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "max_steps": self.max_steps,
            "stop_on_success": self.stop_on_success,
            "attempt_count": self._attempt_count,
            "budget": self._budget,
            "last_success": self._last_success,
            "stop_reason": self._stop_reason,
            "history": self._history,
        }

    def load_state(self, state: Dict[str, Any]) -> None:
        self.scenario_id = state.get("scenario_id", self.scenario_id)
        self.max_steps = state.get("max_steps", self.max_steps)
        self.stop_on_success = state.get("stop_on_success", self.stop_on_success)
        self._attempt_count = state.get("attempt_count", 0)
        self._budget = state.get("budget", self._budget)
        self._last_success = state.get("last_success", False)
        self._stop_reason = state.get("stop_reason", None)
        self._history = state.get("history", [])
        self.scenario = get_scenario(self.scenario_id) or self.scenario
