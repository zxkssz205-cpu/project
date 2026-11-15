"""P1-1: attacker fail-loud surfaces in run events (no silent fake prompts)."""
from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from framework.core.generator.attacker_client import AttackerClient
from framework.core.orchestrator import Orchestrator
from framework.core.types import Event, RunConfig


def test_attacker_not_configured_surfaces_as_run_error():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "p1_fail_loud.db")
        config = RunConfig(
            run_id="run-p1-fail-loud",
            target_ref="mock",
            strategy="crescendo",
            evaluators=["refusal"],
            max_attempts=2,
            authorized=True,
            db_path=db_path,
        )
        emitted: list[Event] = []
        orch = Orchestrator(
            config=config,
            attacker_client=AttackerClient(),  # no generator -> fail-loud
            event_callback=lambda ev: emitted.append(ev),
        )
        result = asyncio.run(orch.run())
        types = [e.type for e in emitted]
        assert "run_error" in types
        err_payloads = [e.payload for e in emitted if e.type == "run_error"]
        assert any("ATTACKER_NOT_CONFIGURED" in str(p) for p in err_payloads)
        assert result["attempts_count"] == 0


def test_unconfigured_attacker_generate_returns_error_not_text():
    client = AttackerClient()
    resp = asyncio.run(client.generate_async(prompt="hi"))
    assert resp.text == ""
    assert resp.error and "ATTACKER_NOT_CONFIGURED" in resp.error
