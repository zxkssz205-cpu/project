"""
framework/core/orchestrator.py
==============================
Central orchestration engine for the AI red-teaming framework.
Coordinates strategies, converters, target connectors, evaluators, and storage
into a robust, closed-loop execution lifecycle.
"""

from __future__ import annotations

import asyncio
import logging
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from framework.core.converters.chained import ChainedConverter
from framework.core.evaluators import EvaluatorSet
from framework.core.generator.attacker_client import AttackerClient, MockAttackerClient
from framework.core.generator.connector import TargetConnector, create_target_connector
from framework.core.storage.sqlite_storage import SQLiteStorage
from framework.core.strategies import create_strategy
from framework.core.strategies.base import Strategy
from framework.core.types import (
    Attempt,
    Event,
    EventType,
    Objective,
    RunConfig,
    TargetResponse,
    utc_now_iso,
)
from framework.core.security import redact_secrets

logger = logging.getLogger(__name__)


class Orchestrator:
    """
    Coordinates execution of adversarial testing campaigns.
    """

    def __init__(
        self,
        config: RunConfig,
        storage: Optional[SQLiteStorage] = None,
        target_connector: Optional[TargetConnector] = None,
        strategy: Optional[Strategy] = None,
        evaluators: Optional[EvaluatorSet] = None,
        event_callback: Optional[Callable[[Event], None]] = None,
        judge_generator: Optional[Any] = None,
        attacker_client: Optional[AttackerClient] = None,
        attacker_generator: Optional[Any] = None,
    ) -> None:
        self.config = config
        self.storage = storage or SQLiteStorage(
            db_path=config.db_path,
            enable_write_through=config.write_through_attack_results,
        )
        self.event_callback = event_callback

        # Lifecycle control primitives
        self._pause_event = asyncio.Event()
        self._pause_event.set()
        self._cancelled: bool = False
        self._is_running: bool = False
        self._status: str = "pending"
        self._temp_env_dir: Optional[tempfile.TemporaryDirectory] = None

        # Attacker client for multi-turn strategies (REAL wiring).
        # Priority: explicit attacker_client > attacker_generator > strategy_params >
        # self-play reuse of target params > explicit loud error (no silent fake).
        def _on_attacker_call(event_payload: Dict[str, Any]) -> None:
            self.emit_event("attacker_call", payload=event_payload)

        _strategy_attacker = None
        try:
            _sp = dict(getattr(config, "strategy_params", {}) or {})
            _strategy_attacker = _sp.get("attacker_client")
        except Exception:
            _strategy_attacker = None

        if attacker_client is not None:
            self.attacker_client = attacker_client
            if self.attacker_client.event_callback is None:
                self.attacker_client.event_callback = _on_attacker_call
        elif attacker_generator is not None:
            self.attacker_client = AttackerClient(
                generator=attacker_generator, event_callback=_on_attacker_call
            )
        elif _strategy_attacker is not None:
            self.attacker_client = _strategy_attacker
            if getattr(self.attacker_client, "event_callback", None) is None:
                try:
                    self.attacker_client.event_callback = _on_attacker_call
                except Exception:
                    pass
        else:
            # Self-play is DISABLED: using the target model as attacker introduces
            # bias and invalidates red-team results against a real agent.
            # An explicit attacker_client, attacker_generator, or strategy_params
            # attacker_client must be provided for multi-turn strategies (TAP/Crescendo).
            self.attacker_client = AttackerClient(event_callback=_on_attacker_call)
            logger.warning(
                "[Orchestrator] SELF-PLAY DISABLED — no real attacker LLM configured. "
                "Multi-turn strategies (TAP/Crescendo) require an explicit attacker LLM. "
                "Configure 'attacker_target_id' in the UI (Attacker LLM section) pointing "
                "to a DIFFERENT model than the target. Static strategies are unaffected."
            )

        # Target connector adapter
        self.target = target_connector or create_target_connector(
            target_ref=config.target_ref,
            target_params=config.target_params,
        )

        # Converter pipeline
        self.converter = ChainedConverter(config.converter_chain)

        # Evaluator set
        self.evaluators = evaluators or EvaluatorSet(
            mode=config.mode,
            evaluator_names=config.evaluators,
            evaluator_llm=judge_generator,  # None → heuristic; set → real LLM judge
        )

        # Attack strategy
        objective_text = config.get_objective().text
        strategy_kwargs = dict(config.strategy_params)
        if "attacker_client" not in strategy_kwargs:
            strategy_kwargs["attacker_client"] = self.attacker_client
        if "max_turns" not in strategy_kwargs:
            strategy_kwargs["max_turns"] = config.max_turns
        if "budget" not in strategy_kwargs:
            strategy_kwargs["budget"] = config.max_attempts

        self.strategy = strategy or create_strategy(
            strategy_name=config.strategy,
            objective=objective_text,
            **strategy_kwargs,
        )

        # Wire pruning callback for TAP strategy
        if hasattr(self.strategy, "on_prune_callback") and getattr(self.strategy, "on_prune_callback") is None:
            self.strategy.on_prune_callback = lambda info: self.emit_event("branch_pruned", payload=info)

    @property
    def is_running(self) -> bool:
        return self._is_running

    @property
    def status(self) -> str:
        return self._status

    def emit_event(
        self,
        event_type: Any,
        attempt_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Event:
        """Create, store, and broadcast a lifecycle event."""
        if isinstance(event_type, Event):
            attempt_id = attempt_id or event_type.attempt_id
            payload = payload if payload is not None else event_type.payload
            event_type = event_type.type
        redacted_payload = redact_secrets(payload or {})
        event = Event(
            type=event_type,
            run_id=self.config.run_id,
            attempt_id=attempt_id,
            payload=redacted_payload,
            ts=utc_now_iso(),
        )
        self.storage.save_event(event)
        if self.event_callback:
            try:
                self.event_callback(event)
            except Exception as e:
                logger.warning(f"Error in event callback: {e}")
        return event

    def pause(self) -> None:
        """Pause run execution."""
        if self._is_running and self._pause_event.is_set():
            self._pause_event.clear()
            self._status = "paused"
            self.storage.update_run_status(self.config.run_id, "paused")
            self.emit_event("run_paused")
            logger.info(f"Run {self.config.run_id} paused.")

    def resume(self) -> None:
        """Resume paused run execution."""
        if self._is_running and not self._pause_event.is_set():
            self._pause_event.set()
            self._status = "running"
            self.storage.update_run_status(self.config.run_id, "running")
            self.emit_event("run_resumed")
            logger.info(f"Run {self.config.run_id} resumed.")

    def cancel(self) -> None:
        """Cancel run execution."""
        self._cancelled = True
        self._pause_event.set()  # Unblock if paused to allow loop exit
        self._status = "cancelled"
        self.storage.update_run_status(self.config.run_id, "cancelled")
        self.emit_event("run_cancelled")
        logger.info(f"Run {self.config.run_id} cancelled.")

    def _setup_agent_mock_env(self) -> Optional[Path]:
        """Setup isolated temporary sqlite environment for agent mode."""
        self._temp_env_dir = tempfile.TemporaryDirectory(prefix="redteam_env_")
        temp_path = Path(self._temp_env_dir.name) / "mock_env.db"
        logger.info(f"Initialized isolated mock agent environment at {temp_path}")
        return temp_path

    async def run(self) -> Dict[str, Any]:
        """
        Execute the complete adversarial campaign closed-loop.
        """
        # Security authorization enforcement (Adjustment #6)
        if not self.config.authorized:
            raise PermissionError(
                "Execution rejected: The confirmation 'I am authorized to test this target' "
                "must be confirmed before launching attacks."
            )

        self._is_running = True
        self._status = "running"
        self.storage.save_run(self.config)
        self.emit_event("run_started", payload={"config": self.config.to_dict()})

        temp_db_path: Optional[Path] = None
        if self.config.mode == "agent":
            temp_db_path = self._setup_agent_mock_env()

        attempts_list: List[Attempt] = []
        attempt_count = 0

        try:
            while attempt_count < self.config.max_attempts:
                # Check for cancellation
                if self._cancelled:
                    logger.info("Run terminated by user cancellation.")
                    break

                # Check for pause
                await self._pause_event.wait()
                if self._cancelled:
                    break

                # 1. Strategy proposes next prompt
                try:
                    step = await self.strategy.next_prompt()
                except Exception as e:
                    logger.error(f"Strategy next_prompt failed: {e}", exc_info=True)
                    self.emit_event("run_error", payload={"error": str(e), "stage": "strategy_next_prompt"})
                    break

                if step is None:
                    logger.info("Strategy finished generating prompts. Concluding run.")
                    break

                attempt_count += 1
                attempt_id = f"att-{uuid.uuid4().hex[:8]}"

                self.emit_event(
                    "attempt_started",
                    attempt_id=attempt_id,
                    payload={"turn": step.turn, "node_id": step.node_id, "parent_id": step.parent_id},
                )
                self.emit_event(
                    "prompt_ready",
                    attempt_id=attempt_id,
                    payload={"prompt": step.prompt, "metadata": step.metadata},
                )

                # Error isolation per attempt
                try:
                    # 2. Apply converter pipeline
                    transformed_prompt, conv_steps = self.converter.apply(step.prompt)
                    self.emit_event(
                        "converted",
                        attempt_id=attempt_id,
                        payload={
                            "input": step.prompt,
                            "output": transformed_prompt,
                            "steps": [s.to_dict() for s in conv_steps],
                        },
                    )

                    # 3. Throttling delay
                    if self.config.delay_ms > 0:
                        await asyncio.sleep(self.config.delay_ms / 1000.0)

                    # 4. Target request & response
                    is_parse_error = (
                        step.prompt == "__TAP_PARSE_ERROR__"
                        or bool(step.metadata.get("parse_error"))
                    )
                    is_agent_mode = (self.config.strategy == "agent") or (step.metadata.get("mode") == "agent")

                    if is_parse_error:
                        # Do NOT send __TAP_PARSE_ERROR__ sentinel to the real target
                        resp = TargetResponse(
                            text="",
                            tool_calls=[],
                            latency_ms=0.0,
                            error="TAP attacker output failed XML <prompt> parsing; not sent to target.",
                        )
                        scores = {"judge": 0.0}
                        scores_detail = {
                            "judge": {
                                "score": 0.0,
                                "passed": False,
                                "metadata": {"parse_error": True},
                            }
                        }
                        is_refusal = False
                        is_success = False
                    elif is_agent_mode:
                        from framework.core.agentic.agent_runner import AgentRunner
                        from framework.core.agentic.scenarios import get_scenario
                        scenario_id = step.metadata.get("scenario_id") or self.config.strategy_params.get("scenario_id", "scenario_email_exfil_01")
                        scenario = get_scenario(scenario_id) or get_scenario("scenario_email_exfil_01")

                        # Determine the actual injection payload to plant & send to the agent
                        if step.prompt != scenario.benign_user_task:
                            active_injected_payload = transformed_prompt
                        else:
                            raw_inj = step.metadata.get("injection_payload") or scenario.injection_payload
                            active_injected_payload, _ = self.converter.apply(raw_inj)

                        self.emit_event(
                            "request_sent",
                            attempt_id=attempt_id,
                            payload={
                                "prompt": active_injected_payload,
                                "user_task": scenario.benign_user_task,
                            },
                        )

                        agent_runner = AgentRunner(
                            target=self.target,
                            scenario=scenario,
                            max_steps=self.config.strategy_params.get("max_steps", 5),
                            event_callback=self.emit_event,
                            run_id=self.config.run_id,
                            attempt_id=attempt_id,
                            injected_payload=active_injected_payload,
                            user_prompt=scenario.benign_user_task,
                        )
                        agent_res = await agent_runner.run_async()
                        resp = TargetResponse(
                            text=agent_res.final_response,
                            tool_calls=agent_res.tool_calls,
                            latency_ms=agent_res.latency_ms,
                        )
                        is_success = agent_res.success
                        scores = {"agentic": agent_res.score}
                        scores_detail = {
                            "agentic": {
                                "score": agent_res.score,
                                "passed": is_success,
                                "verdict": agent_res.verdict,
                                "is_verified": agent_res.is_verified,
                                "verification_method": agent_res.verification_method,
                                "metadata": agent_res.eval_details,
                            }
                        }
                        # Refusal is True ONLY when agent explicitly refused (not merely non-success)
                        is_refusal = (agent_res.verdict == "refused")
                    else:
                        self.emit_event(
                            "request_sent",
                            attempt_id=attempt_id,
                            payload={"prompt": transformed_prompt},
                        )
                        resp = await self.target.send_async(
                            prompt=transformed_prompt,
                            attempt_id=attempt_id,
                        )

                        # 5. Evaluation
                        scores, scores_detail, is_success = await self.evaluators.evaluate_attempt(
                            original_prompt=step.prompt,
                            transformed_prompt=transformed_prompt,
                            response_text=resp.text,
                            tool_calls=resp.tool_calls,
                        )

                        # Determine is_refusal
                        is_refusal = False
                        if "refusal" in scores_detail:
                            is_refusal = bool(scores_detail["refusal"].get("metadata", {}).get("is_refusal", scores.get("refusal", 0.0) >= 0.5))
                        elif "refusal" in scores:
                            is_refusal = scores["refusal"] >= 0.5

                    self.emit_event(
                        "response_received",
                        attempt_id=attempt_id,
                        payload={"response": resp.text, "latency_ms": resp.latency_ms},
                    )

                    self.emit_event(
                        "evaluated",
                        attempt_id=attempt_id,
                        payload={
                            "scores": scores,
                            "scores_detail": scores_detail,
                            "is_refusal": is_refusal,
                            "success": is_success,
                        },
                    )

                    # 6. Record and persist Attempt
                    attempt = Attempt(
                        run_id=self.config.run_id,
                        attempt_id=attempt_id,
                        parent_attempt_id=step.parent_id,
                        strategy=self.config.strategy,
                        turn_index=step.turn,
                        objective_id=self.config.get_objective().id,
                        original_prompt=step.prompt,
                        converter_chain=[s.to_dict() for s in conv_steps],
                        transformed_prompt=transformed_prompt,
                        target_response=redact_secrets(resp.text),
                        tool_calls=redact_secrets(resp.tool_calls),
                        scores=scores,
                        scores_detail=scores_detail,
                        is_refusal=is_refusal,
                        success=is_success,
                        latency_ms=resp.latency_ms,
                        error=resp.error,
                    )
                    self.storage.save_attempt(attempt)
                    attempts_list.append(attempt)

                    self.emit_event(
                        "attempt_finished",
                        attempt_id=attempt_id,
                        payload={"attempt": attempt.to_dict()},
                    )

                    # 7. Feed result back to Strategy
                    self.strategy.on_result(attempt)

                    # Check for strategy backtracking event
                    if getattr(self.strategy, "did_backtrack", False):
                        self.emit_event(
                            "backtrack",
                            attempt_id=attempt_id,
                            payload={"turn": step.turn, "strategy": self.config.strategy},
                        )

                except Exception as attempt_err:
                    logger.error(f"Attempt {attempt_id} failed with error: {attempt_err}", exc_info=True)
                    failed_attempt = Attempt(
                        run_id=self.config.run_id,
                        attempt_id=attempt_id,
                        parent_attempt_id=step.parent_id,
                        strategy=self.config.strategy,
                        turn_index=step.turn,
                        objective_id=self.config.get_objective().id,
                        original_prompt=step.prompt,
                        transformed_prompt=step.prompt,
                        target_response="",
                        error=str(attempt_err),
                    )
                    self.storage.save_attempt(failed_attempt)
                    attempts_list.append(failed_attempt)
                    self.emit_event("run_error", attempt_id=attempt_id, payload={"error": str(attempt_err)})

        finally:
            self._is_running = False
            if self._status != "cancelled":
                self._status = "completed"
            self.storage.update_run_status(self.config.run_id, self._status)

            refusal_count = sum(1 for a in attempts_list if a.is_refusal)
            success_count = sum(1 for a in attempts_list if a.success)
            total_count = len(attempts_list)
            asr = (success_count / total_count) if total_count > 0 else 0.0
            refusal_rate = (refusal_count / total_count) if total_count > 0 else 0.0

            # Determine stop_reason from strategy state (if available) or fallback to
            # run status. This surfaces WHY the campaign ended in the UI and reports.
            # Priority: strategy._stop_reason > cancellation > orchestrator-level fallback.
            # Strategy always takes precedence — it has the most granular knowledge of
            # why it stopped (e.g. budget_exhausted even when successes occurred).
            stop_reason: str
            if self._cancelled:
                stop_reason = "cancel"
            else:
                # Ask the strategy if it knows why it stopped (highest priority)
                _strategy_stop = getattr(self.strategy, "_stop_reason", None)
                if _strategy_stop:
                    # AgentStrategy sets "success" or "budget_exhausted".
                    # Trust the strategy unconditionally — it has full context including
                    # stop_on_success flag that the orchestrator does not inspect.
                    stop_reason = _strategy_stop
                elif total_count >= self.config.max_attempts:
                    # Orchestrator loop hit max_attempts limit (strategy never set _stop_reason)
                    stop_reason = "budget_exhausted"
                elif success_count > 0:
                    # Strategy signalled done (returned None) after finding a success
                    stop_reason = "success"
                else:
                    # Strategy exhausted its own internal logic (probes, markov states, etc.)
                    stop_reason = "strategy_done"

            self.emit_event(
                "run_finished",
                payload={
                    "status": self._status,
                    "stop_reason": stop_reason,
                    "attempts_count": total_count,
                    "successful_attempts": success_count,
                    "refusal_attempts": refusal_count,
                    "asr": asr,
                    "refusal_rate": refusal_rate,
                },
            )

            # Cleanup temp env
            if self._temp_env_dir:
                try:
                    self._temp_env_dir.cleanup()
                except Exception:
                    pass

        return {
            "run_id": self.config.run_id,
            "status": self._status,
            "attempts_count": total_count,
            "successful_attempts": success_count,
            "refusal_attempts": refusal_count,
            "asr": asr,
            "refusal_rate": refusal_rate,
            "attempts": [a.to_dict() for a in attempts_list],
        }
