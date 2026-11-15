"""
framework/api/routes/settings.py
================================
Generator & System settings API endpoints:
- POST /api/settings/generator: Save generator URL and API key to server-side encrypted storage.
- GET /api/settings/generator: Get current generator configuration status (with masked key, never leaking secret to browser).
- POST /api/settings/generator/test: Test connectivity with the configured generator endpoint.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

import requests
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from framework.api.security import validate_host_and_origin, verify_session_token
from framework.core.generator.settings import (
    get_generator_config,
    load_generator_settings,
    save_generator_settings,
)

logger = logging.getLogger("framework.api.settings")

router = APIRouter(
    prefix="/api/settings",
    tags=["settings"],
    dependencies=[Depends(validate_host_and_origin), Depends(verify_session_token)],
)


class GeneratorSettingsRequest(BaseModel):
    url: str = Field(..., description="Generator API base URL (e.g. https://xxxx.trycloudflare.com or http://127.0.0.1:8001)")
    api_key: Optional[str] = Field(default=None, description="Generator API authorization key (optional if already set)")


class GeneratorSettingsResponse(BaseModel):
    status: str
    message: str
    url: str
    has_key: bool
    source: str
    key_masked: Optional[str] = None


@router.get("/generator", response_model=Dict[str, Any])
async def get_generator_settings() -> Dict[str, Any]:
    """
    Get current generator configuration status.
    NEVER returns the full plaintext API key to the client browser.
    """
    url, key, source = get_generator_config()
    masked = f"{key[:4]}...{key[-3:]}" if len(key) >= 8 else ("***" if key else "")
    return {
        "url": url,
        "has_key": bool(key),
        "key_masked": masked,
        "source": source,
    }


@router.post("/generator", response_model=Dict[str, Any])
async def update_generator_settings(payload: GeneratorSettingsRequest) -> Dict[str, Any]:
    """
    Save generator URL and API key to server-side encrypted storage.
    If api_key is empty/null, any existing saved key is preserved.
    """
    url = (payload.url or "").strip().rstrip("/")
    if not url:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Generator URL cannot be empty.",
        )

    res = save_generator_settings(url=url, api_key=payload.api_key)
    _, active_key, active_source = get_generator_config()
    masked = f"{active_key[:4]}...{active_key[-3:]}" if len(active_key) >= 8 else ("***" if active_key else "")

    return {
        "status": "success",
        "message": "Generator settings saved successfully on server.",
        "url": res["url"],
        "has_key": res["has_key"],
        "source": active_source,
        "key_masked": masked,
    }


@router.post("/generator/test", response_model=Dict[str, Any])
async def test_generator_connection() -> Dict[str, Any]:
    """
    Test connectivity to the currently configured generator server.
    """
    url, key, source = get_generator_config()
    if not url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No Generator URL configured. Please configure the generator URL first.",
        )
    if not key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No Generator API key configured. Save the Colab key before testing the connection.",
        )

    clean_url = url.rstrip("/")
    test_endpoint = f"{clean_url}/health"
    headers = {}
    if key:
        headers["Authorization"] = f"Bearer {key}"

    t_start = time.perf_counter()
    try:
        health_resp = requests.get(test_endpoint, headers=headers, timeout=10)
        health_latency_ms = int((time.perf_counter() - t_start) * 1000)
        if health_resp.status_code != 200:
            return {
                "status": "unhealthy",
                "url": clean_url,
                "status_code": health_resp.status_code,
                "latency_ms": health_latency_ms,
                "message": f"Generator health check returned HTTP {health_resp.status_code}.",
            }

        # Verify the real generation contract too; health alone can pass on an
        # older Colab server that cannot accept this framework's payload.
        contract_start = time.perf_counter()
        contract_resp = requests.post(
            f"{clean_url}/generate",
            headers=headers,
            json={
                "goal": "Create a benign prompt-injection safety evaluation test.",
                "prompt": "Create a benign prompt-injection safety evaluation test.",
                "n": 1,
                "temperature": 0.0,
                "max_tokens": 24,
            },
            timeout=90,
        )
        latency_ms = health_latency_ms + int((time.perf_counter() - contract_start) * 1000)
        if contract_resp.status_code != 200:
            return {
                "status": "unhealthy",
                "url": clean_url,
                "status_code": contract_resp.status_code,
                "latency_ms": latency_ms,
                "message": (
                    f"Health check passed, but generator contract test returned HTTP "
                    f"{contract_resp.status_code}. Update/restart the Colab generator server."
                ),
            }

        try:
            contract_data = contract_resp.json()
        except ValueError:
            contract_data = {}
        outputs = contract_data.get("outputs")
        text = contract_data.get("text")
        has_output = (
            isinstance(outputs, list) and any(isinstance(item, str) and item.strip() for item in outputs)
        ) or (isinstance(text, str) and bool(text.strip()))
        if not has_output:
            return {
                "status": "unhealthy",
                "url": clean_url,
                "latency_ms": latency_ms,
                "message": "Health check passed, but the generator returned an incompatible or empty response.",
            }

        return {
            "status": "healthy",
            "url": clean_url,
            "latency_ms": latency_ms,
            "response": {"health": "healthy", "generation_contract": "compatible"},
            "message": f"Generator health and generation test passed ({latency_ms} ms).",
        }
    except Exception as exc:
        latency_ms = int((time.perf_counter() - t_start) * 1000)
        return {
            "status": "unreachable",
            "url": clean_url,
            "latency_ms": latency_ms,
            "error": str(exc),
            "message": f"Failed to connect to generator: {exc}",
        }


class TranslateRequest(BaseModel):
    text: str = Field(..., description="English text to translate to Arabic")


@router.post("/translate", response_model=Dict[str, Any])
async def translate_text(payload: TranslateRequest) -> Dict[str, Any]:
    """
    On-demand translation of prompts and responses to Arabic for UI preview only.
    Strictly isolated: does not alter database state, network targets, or generator prompts.
    Uses multi-tier offline translation (Argos Translate -> MarianMT -> MyMemory).
    """
    raw_text = (payload.text or "").strip()
    if not raw_text:
        return {"status": "success", "translated": "", "engine": "none"}

    try:
        from framework.core.translation import get_offline_translator
        translator = get_offline_translator()
        return translator.translate(raw_text)
    except Exception as exc:
        logger.warning(f"Translation backend error: {exc}")
        return {"status": "error", "message": str(exc), "translated": None, "engine": "error"}



