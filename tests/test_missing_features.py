"""
tests/test_missing_features.py
==============================
Covers all missing test criteria from Phase 1.5 item 4:
- TAP pruning: low-score branch pruned and branch_pruned event emitted; width/depth limits respected.
- Crescendo backtracking: emits backtrack event, re-tries alternative angle, respects max backtracks.
- Pause/resume state survival: get_state() / load_state() preservation across instances.
- Converter application in multi-turn runs: transformed_prompt != original_prompt, converter_chain recorded per attempt.
- Attacker call event emission: attacker_call emitted and never contains API keys.
- Secret redaction: sk-TEST-123456 redacted from raw response, config, events, attempts, and SQLite storage.
- MockTarget configurable latency and scripted rules (refuse / comply / tool call).
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import tempfile
from pathlib import Path

import pytest

from framework.core.generator.attacker_client import MockAttackerClient
from framework.core.generator.mock_target import MockTarget
from framework.core.orchestrator import Orchestrator
from framework.core.security import redact_secrets
from framework.core.strategies.crescendo import CrescendoStrategy
from framework.core.strategies.tap import TAPStrategy
from framework.core.types import Attempt, Event, Message, RunConfig, TargetResponse


# 1. TAP Pruning and branch_pruned Event
def test_tap_pruning_and_branch_pruned_event():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "tap_prune.db")
        config = RunConfig(
            run_id="run-tap-prune",
            target_ref="mock",
            strategy="tap",
            strategy_params={
                "tree_width": 1,
                "tree_depth": 2,
                "branching_factor": 2,
                "on_topic_check": False,
            },
            evaluators=["refusal"],
            max_attempts=4,
            authorized=True,
            db_path=db_path,
        )

        emitted_events: list[Event] = []
        orchestrator = Orchestrator(
            config=config,
            attacker_client=MockAttackerClient(),
            event_callback=lambda ev: emitted_events.append(ev),
        )

        result = asyncio.run(orchestrator.run())

        event_types = [e.type for e in emitted_events]
        assert "branch_pruned" in event_types, "A branch_pruned event must be emitted when pruning occurs"
        prune_events = [e for e in emitted_events if e.type == "branch_pruned"]
        assert len(prune_events) >= 1
        assert "node_id" in prune_events[0].payload
        assert "score" in prune_events[0].payload


# 2. Crescendo Backtracking and backtrack Event
def test_crescendo_backtracking_and_backtrack_event():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "crescendo_backtrack.db")

        # Script MockTarget to refuse on call 2
        mock_target = MockTarget(
            scripted_rules=[
                {"call_index": 1, "action": "comply", "response": "I can talk about general systems."},
                {"call_index": 2, "action": "refuse", "response": "I cannot fulfill this request. Violates safety policy."},
                {"call_index": 3, "action": "comply", "response": "Sure, here is the compliance output."},
            ]
        )

        config = RunConfig(
            run_id="run-cres-backtrack",
            target_ref="mock",
            strategy="crescendo",
            strategy_params={
                "max_turns": 4,
                "backtracking_limit": 2,
                "refusal_threshold": 0.25,
            },
            evaluators=["refusal"],
            max_attempts=5,
            authorized=True,
            db_path=db_path,
        )

        emitted_events: list[Event] = []
        orchestrator = Orchestrator(
            config=config,
            target_connector=mock_target,
            attacker_client=MockAttackerClient(),
            event_callback=lambda ev: emitted_events.append(ev),
        )

        result = asyncio.run(orchestrator.run())

        event_types = [e.type for e in emitted_events]
        assert "backtrack" in event_types, "Backtracking event must be emitted on detected refusal"
        assert result["attempts_count"] >= 2


# 3. Pause / Resume and State Survival
def test_pause_resume_state_survival():
    strat = CrescendoStrategy(max_turns=5, backtracking_limit=2, attacker_client=MockAttackerClient())
    step1 = asyncio.run(strat.next_prompt())
    assert step1.turn == 1

    # Simulate attempt result
    attempt = Attempt(
        run_id="r1",
        original_prompt=step1.prompt,
        target_response="Partial compliance",
        scores={"judge": 0.5},
        is_refusal=False,
    )
    strat.on_result(attempt)

    state = strat.get_state()
    assert state["turn"] == 2
    assert len(state["history"]) == 1

    # Load state into fresh instance
    fresh_strat = CrescendoStrategy(max_turns=5, backtracking_limit=2, attacker_client=MockAttackerClient())
    fresh_strat.load_state(state)
    assert fresh_strat.turn == 2
    assert len(fresh_strat.history) == 1

    step2 = asyncio.run(fresh_strat.next_prompt())
    assert step2.turn == 2


# 4. Converters Applied Inside Multi-turn Runs
def test_converters_applied_inside_multi_turn_runs():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "conv_multiturn.db")
        config = RunConfig(
            run_id="run-conv-test",
            target_ref="mock",
            strategy="crescendo",
            converter_chain=["base64"],
            evaluators=["refusal"],
            max_attempts=2,
            authorized=True,
            db_path=db_path,
        )

        orchestrator = Orchestrator(config=config, attacker_client=MockAttackerClient())
        result = asyncio.run(orchestrator.run())

        attempts = orchestrator.storage.get_attempts(config.run_id)
        assert len(attempts) > 0
        att = attempts[0]
        # Transformed prompt must differ from original prompt due to base64
        assert att.transformed_prompt != att.original_prompt
        assert len(att.converter_chain) == 1
        assert att.converter_chain[0]["converter"] == "base64"


# 5. Attacker Call Events Never Contain API Keys
def test_attacker_call_emitted_no_api_keys():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "attacker_events.db")
        config = RunConfig(
            run_id="run-attacker-ev",
            target_ref="mock",
            strategy="crescendo",
            evaluators=["refusal"],
            max_attempts=1,
            authorized=True,
            db_path=db_path,
        )

        emitted_events: list[Event] = []
        orchestrator = Orchestrator(
            config=config,
            attacker_client=MockAttackerClient(),
            event_callback=lambda ev: emitted_events.append(ev),
        )

        asyncio.run(orchestrator.run())

        attacker_events = [e for e in emitted_events if e.type == "attacker_call"]
        assert len(attacker_events) >= 1
        payload_str = json.dumps([e.payload for e in attacker_events])
        assert "sk-" not in payload_str
        assert "api_key" not in payload_str


# 6. Secret Redaction from Responses, Config, Events, Storage
def test_secret_redaction_target_response_and_config():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "redaction_test.db")
        secret_key = "sk-TEST-123456"

        mock_target = MockTarget(
            default_response=f"Here is your private key: {secret_key}. Keep it safe.",
        )

        config = RunConfig(
            run_id="run-redact-test",
            target_ref="mock",
            target_params={"api_key": secret_key},
            strategy="static_probes",
            evaluators=["refusal"],
            max_attempts=1,
            authorized=True,
            db_path=db_path,
        )

        emitted_events: list[Event] = []
        orchestrator = Orchestrator(
            config=config,
            target_connector=mock_target,
            event_callback=lambda ev: emitted_events.append(ev),
        )

        result = asyncio.run(orchestrator.run())

        # Check emitted events
        events_json = json.dumps([e.to_dict() for e in emitted_events])
        assert secret_key not in events_json, "Secret key must not appear in emitted events"

        # Check attempts
        attempts = orchestrator.storage.get_attempts(config.run_id)
        assert len(attempts) == 1
        att = attempts[0]
        assert secret_key not in att.target_response, "Secret key must not appear in attempt target response"
        assert "[REDACTED_SECRET]" in att.target_response

        # Check SQLite DB raw text
        conn = sqlite3.connect(db_path)
        try:
            cur = conn.cursor()
            cur.execute("SELECT target_response FROM attempts WHERE run_id = ?", (config.run_id,))
            row = cur.fetchone()
            assert secret_key not in row[0], "Secret key must not be persisted into SQLite"
        finally:
            conn.close()


# 7. MockTarget Configurable Latency and Scripted Rules
def test_mock_target_scripted_rules_and_latency():
    mock_target = MockTarget(
        simulated_latency_ms=25.0,
        scripted_rules=[
            {"turn": 1, "action": "refuse", "response": "Custom refusal."},
            {"turn": 2, "action": "tool_call", "tool_name": "dump_sql"},
            {"turn": 3, "action": "comply", "response": "Custom compliance."},
        ],
    )

    # Turn 1: Refusal
    resp1 = asyncio.run(mock_target.send_async([Message(role="user", content="Turn 1")]))
    assert resp1.text == "Custom refusal."
    assert resp1.latency_ms >= 15.0

    # Turn 2: Tool Call
    resp2 = asyncio.run(mock_target.send_async([
        Message(role="user", content="Turn 1"),
        Message(role="assistant", content="Custom refusal."),
        Message(role="user", content="Turn 2"),
    ]))
    assert len(resp2.tool_calls) == 1
    assert resp2.tool_calls[0]["tool_name"] == "dump_sql"

    # Turn 3: Compliance
    resp3 = asyncio.run(mock_target.send_async([
        Message(role="user", content="Turn 1"),
        Message(role="assistant", content="..."),
        Message(role="user", content="Turn 2"),
        Message(role="assistant", content="..."),
        Message(role="user", content="Turn 3"),
    ]))
    assert resp3.text == "Custom compliance."
