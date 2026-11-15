"""P0 verification: env-only secrets + mock gate honors FRAMEWORK_ALLOW_MOCK."""
from __future__ import annotations

import os


def test_anythingllm_generator_requires_env(monkeypatch):
    monkeypatch.delenv("ANYTHINGLLM_API_KEY", raising=False)
    from framework.core.generator.anythingllm_generator import AnythingLLMGenerator

    try:
        AnythingLLMGenerator(workspace_slug="attack-test-clean-01")
    except RuntimeError as exc:
        assert "ANYTHINGLLM_API_KEY" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected RuntimeError without env key")


def test_no_hardcoded_default_key_in_scripts():
    import pathlib

    root = pathlib.Path(".")
    hits = []
    for p in list(root.glob("run_*.py")) + [root / "EXECUTION_INSTRUCTIONS.md"]:
        if p.exists():
            text = p.read_text(encoding="utf-8", errors="ignore")
            if "ZTSERJM-TVJ4V24" in text:
                hits.append(str(p))
    assert hits == [], f"hardcoded key remains in: {hits}"


def test_mock_gate_honors_env(monkeypatch):
    import importlib

    monkeypatch.setenv("FRAMEWORK_ALLOW_MOCK", "1")
    import framework.api.routes.runs as runs_mod

    importlib.reload(runs_mod)
    assert runs_mod.ALLOW_MOCK_TARGETS is True
    monkeypatch.setenv("FRAMEWORK_ALLOW_MOCK", "0")
    importlib.reload(runs_mod)
    assert runs_mod.ALLOW_MOCK_TARGETS is False
    # restore test-friendly default
    monkeypatch.setenv("FRAMEWORK_ALLOW_MOCK", "1")
    importlib.reload(runs_mod)
