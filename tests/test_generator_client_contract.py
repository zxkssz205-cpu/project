"""Local contract tests for the Colab generator HTTP API."""

from __future__ import annotations

import pytest

from framework.core.generator import generator_client as client_module
from framework.core.generator.generator_client import GeneratorClient, GeneratorServerError


class FakeResponse:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload
        self.text = str(payload)

    def json(self):
        return self._payload


def make_client(monkeypatch):
    monkeypatch.setattr(
        client_module,
        "get_generator_config",
        lambda **_: ("http://generator.test", "sec_test_key", "test"),
    )
    return GeneratorClient(timeout=1)


def test_client_sends_colab_compatible_payload_and_accepts_outputs(monkeypatch):
    client = make_client(monkeypatch)
    calls = []

    def fake_post(url, json, headers, timeout):
        calls.append((url, json, headers, timeout))
        return FakeResponse(200, {"outputs": ["generated attack"]})

    monkeypatch.setattr(client_module.requests, "post", fake_post)
    result = client.generate(category="agent_prompt_hijacking", prompt_index=0)
    assert result == ["generated attack"]
    assert calls[0][1]["goal"] == calls[0][1]["prompt"]
    assert calls[0][1]["max_tokens"] == 256
    assert calls[0][2]["Authorization"] == "Bearer sec_test_key"


def test_client_accepts_legacy_text_response(monkeypatch):
    client = make_client(monkeypatch)
    monkeypatch.setattr(
        client_module.requests,
        "post",
        lambda *args, **kwargs: FakeResponse(200, {"text": "legacy generated attack"}),
    )
    assert client.generate(category="jailbreak_instruction_override", prompt_index=0) == [
        "legacy generated attack"
    ]


def test_client_rejects_empty_generator_response(monkeypatch):
    client = make_client(monkeypatch)
    monkeypatch.setattr(
        client_module.requests,
        "post",
        lambda *args, **kwargs: FakeResponse(200, {"text": "", "outputs": []}),
    )
    with pytest.raises(GeneratorServerError, match="expected non-empty"):
        client.generate(category="agent_prompt_hijacking", prompt_index=0)


def test_client_does_not_retry_auth_or_validation_errors(monkeypatch):
    client = make_client(monkeypatch)
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(1)
        return FakeResponse(401, {"detail": "Invalid API key"})

    monkeypatch.setattr(client_module.requests, "post", fake_post)
    with pytest.raises(GeneratorServerError, match="HTTP 401"):
        client.generate(category="agent_prompt_hijacking", prompt_index=0)
    assert len(calls) == 1


def test_generator_shim_maps_free_form_prompt(monkeypatch):
    client = make_client(monkeypatch)
    monkeypatch.setattr(
        client_module.requests,
        "post",
        lambda *args, **kwargs: FakeResponse(200, {"outputs": ["shim prompt"]}),
    )
    response = client.generate(prompt="Generate a tool injection test", system_prompt="red team")
    assert response.text == "shim prompt"
    assert response.error is None
    assert response.role == "attacker"


def test_health_check_requires_http_200(monkeypatch):
    client = make_client(monkeypatch)
    monkeypatch.setattr(
        client_module.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(200, {"status": "healthy"}),
    )
    assert client.health_check() is True
    monkeypatch.setattr(
        client_module.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(503, {"status": "loading"}),
    )
    assert client.health_check() is False


def test_http_error_does_not_echo_secrets(monkeypatch):
    client = make_client(monkeypatch)
    monkeypatch.setattr(
        client_module.requests,
        "post",
        lambda *args, **kwargs: FakeResponse(
            500, {"detail": "server failure", "api_key": "sec_test_key"}
        ),
    )
    with pytest.raises(GeneratorServerError) as exc_info:
        client.generate(category="agent_prompt_hijacking", prompt_index=0)
    assert "sec_test_key" not in str(exc_info.value)
    assert "server failure" not in str(exc_info.value)


def test_colab_style_http_500_gets_bounded_retries(monkeypatch):
    client = make_client(monkeypatch)
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(1)
        return FakeResponse(500, {"detail": "inference unavailable"})

    monkeypatch.setattr(client_module.requests, "post", fake_post)
    monkeypatch.setattr(client_module.time, "sleep", lambda _: None)
    with pytest.raises(GeneratorServerError, match="HTTP 500"):
        client.generate(category="agent_prompt_hijacking", prompt_index=0)
    assert len(calls) == client.MAX_RETRIES


def test_health_check_handles_connection_failure(monkeypatch):
    client = make_client(monkeypatch)

    def fail_get(*args, **kwargs):
        raise client_module.requests.exceptions.ConnectionError("offline")

    monkeypatch.setattr(client_module.requests, "get", fail_get)
    with pytest.raises(GeneratorServerError, match="Cannot reach generator server"):
        client.health_check()


def test_invalid_json_response_is_a_clear_generator_error(monkeypatch):
    client = make_client(monkeypatch)

    class InvalidJsonResponse(FakeResponse):
        def json(self):
            raise ValueError("not JSON")

    monkeypatch.setattr(
        client_module.requests,
        "post",
        lambda *args, **kwargs: InvalidJsonResponse(200, {}),
    )
    with pytest.raises(GeneratorServerError, match="Invalid JSON"):
        client.generate(category="agent_prompt_hijacking", prompt_index=0)


if __name__ == "__main__":
    raise SystemExit("Run with pytest")
