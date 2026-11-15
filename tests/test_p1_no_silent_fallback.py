"""P1-2: no silent model fallback in AnythingLLMGenerator."""
from __future__ import annotations

import pytest


def test_no_fallback_attrs_or_kwargs(monkeypatch):
    monkeypatch.setenv("ANYTHINGLLM_API_KEY", "DUMMY-KEY-FOR-TEST")
    from framework.core.generator.anythingllm_generator import AnythingLLMGenerator

    assert not hasattr(AnythingLLMGenerator, "_OLLAMA_FALLBACK_URL")
    assert not hasattr(AnythingLLMGenerator, "_OLLAMA_FALLBACK_MODEL")
    import framework.core.generator.anythingllm_generator as mod

    assert not hasattr(mod, "_OLLAMA_FALLBACK_URL")
    assert not hasattr(mod, "_OLLAMA_FALLBACK_MODEL")

    gen = AnythingLLMGenerator(workspace_slug="ws-test")
    assert not hasattr(gen, "_fallback_ollama_url")
    assert not hasattr(gen, "_fallback_ollama_model")

    with pytest.raises(TypeError):
        AnythingLLMGenerator(workspace_slug="ws-test", fallback_ollama_url="http://x")


def test_failure_returns_error_not_other_model(monkeypatch):
    monkeypatch.setenv("ANYTHINGLLM_API_KEY", "DUMMY-KEY-FOR-TEST")
    from framework.core.generator.anythingllm_generator import AnythingLLMGenerator

    gen = AnythingLLMGenerator(workspace_slug="ws-test", base_url="http://127.0.0.1:1/api/v1", timeout=2)
    resp = gen.generate(prompt="hello")
    assert resp.error is not None
    assert resp.text == "" or isinstance(resp.text, str)
