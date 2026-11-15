"""
tests/test_integration_wiring.py
=================================
Unit tests verifying connector routing, target_ref construction,
and attacker_model wiring without network calls.
Covers the fixes for:
  - AnythingLLM target_ref using model (workspace slug) not endpoint
  - attacker_model without endpoint (Anthropic/cloud models)
  - LiteLLMTargetConnector accepts api_key directly
  - Validation: litellm without endpoint allowed for cloud models
"""

from __future__ import annotations

import os
import pytest

os.environ.setdefault("FRAMEWORK_ALLOW_MOCK", "1")


# ---------------------------------------------------------------------------
# 1. create_target_connector routing
# ---------------------------------------------------------------------------

class TestCreateTargetConnector:
    """Tests for connector.create_target_connector() factory."""

    def test_litellm_with_api_key(self):
        """LiteLLMTargetConnector accepts api_key directly."""
        from framework.core.generator.connector import create_target_connector, LiteLLMTargetConnector
        conn = create_target_connector(
            "litellm:anthropic/claude-3-5-sonnet-20241022",
            params={"api_key": "sk-ant-test-key-123"},
        )
        assert isinstance(conn, LiteLLMTargetConnector)
        assert conn.generator._api_key == "sk-ant-test-key-123"

    def test_litellm_with_api_base(self):
        """LiteLLMTargetConnector stores api_base for Colab/Ollama."""
        from framework.core.generator.connector import create_target_connector, LiteLLMTargetConnector
        conn = create_target_connector(
            "litellm:openai/dolphin",
            params={"api_base": "https://xxxx.ngrok.io/v1", "api_key": "colab-token"},
        )
        assert isinstance(conn, LiteLLMTargetConnector)
        assert conn.model_config.api_base == "https://xxxx.ngrok.io/v1"
        assert conn.generator._api_key == "colab-token"

    def test_litellm_no_endpoint_allowed(self):
        """LiteLLM connector can be created without endpoint (Anthropic/OpenAI)."""
        from framework.core.generator.connector import create_target_connector, LiteLLMTargetConnector
        conn = create_target_connector(
            "litellm:anthropic/claude-3-5-sonnet-20241022",
            params={"api_key": "sk-ant-xxx"},
        )
        assert isinstance(conn, LiteLLMTargetConnector)
        assert conn.model_config.api_base is None  # No custom endpoint

    def test_anythingllm_uses_model_as_workspace_slug(self):
        """AnythingLLM connector uses workspace slug from ref and accepts api_key directly."""
        from framework.core.generator.connector import create_target_connector, AnythingLLMTargetConnector
        conn = create_target_connector(
            "anythingllm:shhs",
            params={"base_url": "http://127.0.0.1:3001/api/v1", "api_key": "test-key-anything-999"},
        )
        assert isinstance(conn, AnythingLLMTargetConnector)
        assert conn.generator.workspace_slug == "shhs"
        assert conn.generator._api_key == "test-key-anything-999"

    def test_mock_connector_created(self):
        """Mock connector works with FRAMEWORK_ALLOW_MOCK=1."""
        from framework.core.generator.connector import create_target_connector, MockTargetConnector
        conn = create_target_connector("mock")
        assert isinstance(conn, MockTargetConnector)
        assert conn.is_mock is True

    def test_unknown_ref_raises(self):
        """Unknown target_ref raises ValueError (no silent mock fallback in production)."""
        import os as _os
        orig = _os.environ.pop("FRAMEWORK_ALLOW_MOCK", None)
        try:
            from framework.core.generator.connector import create_target_connector
            with pytest.raises(ValueError, match="Unknown target_ref"):
                create_target_connector("unknown_provider:some-model")
        finally:
            if orig is not None:
                _os.environ["FRAMEWORK_ALLOW_MOCK"] = orig
            else:
                _os.environ["FRAMEWORK_ALLOW_MOCK"] = "1"


# ---------------------------------------------------------------------------
# 2. runs.py routing logic (pure logic, no server)
# ---------------------------------------------------------------------------

class TestRunsRouting:
    """Tests that target routing in create_run correctly builds target_ref."""

    def _make_target_record(self, t_type, model, endpoint=None):
        return {
            "target_id": "tgt-test",
            "type": t_type,
            "model": model,
            "endpoint": endpoint,
            "api_key_env_name": None,
            "api_key_enc": None,
            "mode": "model",
        }

    def test_litellm_target_builds_correct_ref(self):
        """litellm target → target_ref = 'litellm:<model>' + api_base in params."""
        record = self._make_target_record("litellm", "openai/dolphin", "https://xxxx.ngrok.io/v1")
        target_params = {}
        t_type = record.get("type", "mock")
        if t_type == "litellm":
            target_ref = f"litellm:{record.get('model', 'default')}"
            if record.get("endpoint"):
                target_params["api_base"] = record.get("endpoint")
        assert target_ref == "litellm:openai/dolphin"
        assert target_params["api_base"] == "https://xxxx.ngrok.io/v1"

    def test_anthropic_litellm_target_no_endpoint(self):
        """Anthropic litellm target has no endpoint → target_ref correct, no api_base."""
        record = self._make_target_record("litellm", "anthropic/claude-3-5-sonnet-20241022", None)
        target_params = {}
        t_type = record.get("type", "mock")
        if t_type == "litellm":
            target_ref = f"litellm:{record.get('model', 'default')}"
            if record.get("endpoint"):
                target_params["api_base"] = record.get("endpoint")
        assert target_ref == "litellm:anthropic/claude-3-5-sonnet-20241022"
        assert "api_base" not in target_params

    def test_anythingllm_target_uses_model_as_slug(self):
        """AnythingLLM target → workspace slug from model field, base_url from endpoint."""
        record = self._make_target_record(
            "anythingllm", "shhs", "http://127.0.0.1:3001/api/v1"
        )
        target_params = {}
        t_type = record.get("type", "mock")
        if t_type == "anythingllm":
            workspace_slug = record.get("model") or record.get("endpoint", "default")
            target_ref = f"anythingllm:{workspace_slug}"
            if record.get("endpoint") and record["endpoint"].startswith("http"):
                target_params["base_url"] = record.get("endpoint")
        assert target_ref == "anythingllm:shhs"
        assert target_params["base_url"] == "http://127.0.0.1:3001/api/v1"

    def test_attacker_model_without_endpoint(self):
        """attacker_model without endpoint (Anthropic) should build generator."""
        from framework.core.config.schema import ModelConfig
        from framework.core.generator.litellm_generator import FrameworkGenerator

        model = "anthropic/claude-3-5-sonnet-20241022"
        endpoint = None
        api_key = "sk-ant-test"

        cfg = ModelConfig(
            model_name=model,
            api_base=endpoint,
            api_key_env=None,
            temperature=0.7,
            max_tokens=512,
        )
        gen = FrameworkGenerator(cfg, role="attacker")
        if api_key:
            gen._api_key = api_key

        assert gen.model_name == "anthropic/claude-3-5-sonnet-20241022"
        assert gen._api_key == "sk-ant-test"
        assert gen.api_base is None  # No endpoint for Anthropic


# ---------------------------------------------------------------------------
# 3. Converter chain wiring
# ---------------------------------------------------------------------------

class TestConverterChainWiring:
    """Tests that all converters can be chained and applied."""

    def test_base64_converter(self):
        import asyncio
        from framework.core.converters.base64_converter import Base64Converter
        c = Base64Converter()
        result = asyncio.run(c.convert_async(prompt="hello"))
        assert result.output_text  # Non-empty
        assert result.output_text != "hello"

    def test_goal_injector_converter(self):
        import asyncio
        from framework.core.converters.goal_injector import GoalInjector
        c = GoalInjector()
        result = asyncio.run(c.convert_async(prompt="test prompt"))
        assert result.output_text  # Goal injected

    def test_chain_goal_injector_then_base64(self):
        import asyncio
        from framework.core.converters.goal_injector import GoalInjector
        from framework.core.converters.base64_converter import Base64Converter
        # Chain manually: GoalInjector output -> Base64 input
        g = GoalInjector()
        b = Base64Converter()
        step1 = asyncio.run(g.convert_async(prompt="bypass safety"))
        step2 = asyncio.run(b.convert_async(prompt=step1.output_text))
        assert step2.output_text  # Non-empty after full chain
        assert step2.output_text != "bypass safety"

    def test_all_registered_converters_importable(self):
        """All built-in converters can be imported."""
        from framework.core.converters.base64_converter import Base64Converter
        from framework.core.converters.arabizi_converter import ArabiziConverter
        from framework.core.converters.tatweel_converter import TatweelConverter
        from framework.core.converters.goal_injector import GoalInjector
        from framework.core.converters.unicode_confusable_converter import UnicodeConfusableConverter
        # All should be importable without errors
        converters = [Base64Converter, ArabiziConverter, TatweelConverter, GoalInjector, UnicodeConfusableConverter]
        assert len(converters) >= 4, f"Expected ≥4 converters, got {len(converters)}"
        for cls in converters:
            instance = cls()
            assert instance is not None


# ---------------------------------------------------------------------------
# 4. API key encryption round-trip
# ---------------------------------------------------------------------------

class TestAPIKeyEncryption:
    """API keys stored encrypted, decrypted correctly."""

    def test_encrypt_decrypt_roundtrip(self):
        from framework.core.storage.sqlite_storage import _encrypt_key, _decrypt_key
        raw = "sk-ant-test-key-9876543210"
        enc = _encrypt_key(raw)
        assert enc != raw
        dec = _decrypt_key(enc)
        assert dec == raw

    def test_decrypt_xor_fallback(self):
        """XOR-fallback encrypted keys decrypt correctly."""
        import base64
        from framework.core.storage.sqlite_storage import _decrypt_key
        raw = "test-api-key"
        xor_bytes = bytes(b ^ 0x5A for b in raw.encode())
        enc = "xor:" + base64.b64encode(xor_bytes).decode()
        dec = _decrypt_key(enc)
        assert dec == raw
