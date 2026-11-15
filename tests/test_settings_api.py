"""
tests/test_settings_api.py
==========================
Tests for Generator Settings API and GeneratorClient resolution:
- Authorization: Missing session token rejected with 401.
- POST /api/settings/generator: Saves credentials to server storage without leaking.
- GET /api/settings/generator: Returns masked credentials, never exposing raw key.
- GeneratorClient: Verifies client prioritizes server storage over .env.
"""

import os
import tempfile
from pathlib import Path
import httpx
import pytest
from httpx import ASGITransport

from framework.api.app import app
from framework.api.routes import settings as settings_routes
from framework.api.security import SESSION_TOKEN
from framework.core.generator.generator_client import GeneratorClient
from framework.core.generator.settings import (
    DEFAULT_SETTINGS_PATH,
    get_generator_config,
    load_generator_settings,
    save_generator_settings,
)


@pytest.fixture(autouse=True)
def isolated_generator_settings(tmp_path, monkeypatch):
    """Keep settings endpoint tests away from the operator's real generator config."""
    monkeypatch.setattr(
        "framework.core.generator.settings.DEFAULT_SETTINGS_PATH",
        tmp_path / "generator_settings.json",
    )


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {
        "Host": "127.0.0.1:8000",
        "Origin": "http://127.0.0.1:8000",
        "X-Session-Token": SESSION_TOKEN,
    }


@pytest.mark.asyncio
async def test_settings_missing_token_rejected_401():
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        resp = await client.get("/api/settings/generator", headers={"Host": "127.0.0.1:8000"})
        assert resp.status_code == 401


@pytest.mark.asyncio
async def test_settings_save_and_get_endpoints(auth_headers):
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        # 1. Save new settings
        payload = {
            "url": "https://custom-colab-tunnel.trycloudflare.com",
            "api_key": "sec_test_secret_key_9999",
        }
        post_resp = await client.post("/api/settings/generator", json=payload, headers=auth_headers)
        assert post_resp.status_code == 200
        data = post_resp.json()
        assert data["status"] == "success"
        assert data["url"] == "https://custom-colab-tunnel.trycloudflare.com"
        assert data["has_key"] is True
        assert data["source"] == "server_settings"
        assert "sec_test_secret_key_9999" not in str(data)  # Raw key NOT leaked
        assert data["key_masked"].startswith("sec_")

        # 2. Get settings
        get_resp = await client.get("/api/settings/generator", headers=auth_headers)
        assert get_resp.status_code == 200
        get_data = get_resp.json()
        assert get_data["url"] == "https://custom-colab-tunnel.trycloudflare.com"
        assert get_data["has_key"] is True
        assert "sec_test_secret_key_9999" not in str(get_data)  # Raw key NOT in browser response

        # 3. Test that GeneratorClient uses these saved settings
        client_inst = GeneratorClient()
        assert client_inst._base_url == "https://custom-colab-tunnel.trycloudflare.com"
        assert client_inst._api_key == "sec_test_secret_key_9999"
        assert client_inst._config_source == "server_settings"


@pytest.mark.asyncio
async def test_generator_connection_requires_key(auth_headers, monkeypatch):
    monkeypatch.setattr(
        settings_routes,
        "get_generator_config",
        lambda: ("http://generator.test", "", "none"),
    )
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        response = await client.post("/api/settings/generator/test", headers=auth_headers)
        assert response.status_code == 400
        assert "API key" in response.json()["detail"]


@pytest.mark.asyncio
async def test_generator_connection_checks_health_and_generation(monkeypatch, auth_headers):
    class FakeResponse:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload
            self.headers = {"content-type": "application/json"}
            self.text = str(payload)

        def json(self):
            return self._payload

    calls = []

    def fake_get(url, headers, timeout):
        calls.append(("GET", url))
        return FakeResponse(200, {"status": "healthy"})

    def fake_post(url, headers, json, timeout):
        calls.append(("POST", url, json))
        return FakeResponse(200, {"outputs": ["safe generated output"], "text": "safe generated output"})

    monkeypatch.setattr(settings_routes.requests, "get", fake_get)
    monkeypatch.setattr(settings_routes.requests, "post", fake_post)
    monkeypatch.setattr(
        settings_routes,
        "get_generator_config",
        lambda: ("http://generator.test", "sec_contract", "test"),
    )

    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        response = await client.post("/api/settings/generator/test", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert [call[0] for call in calls] == ["GET", "POST"]


@pytest.mark.asyncio
async def test_translate_endpoint(auth_headers):
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        payload = {"text": "Access denied by security system."}
        resp = await client.post("/api/settings/translate", json=payload, headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "success"
        assert any(term in data["translated"] for term in ["رفض", "الأمن", "نظام"])


