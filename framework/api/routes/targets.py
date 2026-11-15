"""
framework/api/routes/targets.py
===============================
Target connector endpoints: CRUD management with SQLite persistence,
connection testing, and parameter verification.
"""

from __future__ import annotations

import os
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from framework.api.manager import run_manager
from framework.api.security import validate_host_and_origin, verify_session_token
from framework.core.generator.connector import create_target_connector
import re

from framework.core.security import redact_secrets

_ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _reject_raw_secret_env_name(v: str | None) -> str | None:
    """Reject values that look like raw secrets instead of ENV variable names."""
    if v is None:
        return v
    s = v.strip()
    if not s:
        return None
    if not _ENV_NAME_RE.match(s) or s.lower().startswith("sk-") or len(s) > 64:
        raise ValueError(
            f"Invalid api_key_env_name '{v}'. Must be an ENV variable NAME "
            "(e.g. 'ANYTHINGLLM_API_KEY'), never a raw secret value."
        )
    return s

router = APIRouter(
    prefix="/api/targets",
    tags=["targets"],
    dependencies=[Depends(validate_host_and_origin), Depends(verify_session_token)],
)

VALID_TYPES = {"litellm", "anythingllm", "mock"}
VALID_MODES = {"model", "agent"}


class TargetModel(BaseModel):
    name: str = Field(..., description="Descriptive target name")
    type: str = Field(..., description="Target adapter type: 'litellm' | 'anythingllm' | 'mock'")
    endpoint: Optional[str] = Field(default=None, description="API base URL or host endpoint")
    model: Optional[str] = Field(default=None, description="Model identifier or workspace slug")
    api_key_env_name: Optional[str] = Field(default=None, description="ENV variable name holding API key")
    api_key: Optional[str] = Field(default=None, description="Direct API key (stored transiently, injected into env at runtime)")
    mode: str = Field(default="model", description="Testing mode: 'model' or 'agent'")
    params: Dict[str, Any] = Field(default_factory=dict, description="Additional connector parameters")

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        v_clean = v.lower().strip()
        if v_clean not in VALID_TYPES:
            raise ValueError(f"Invalid target type '{v}'. Must be one of: {sorted(VALID_TYPES)}")
        return v_clean

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        v_clean = v.lower().strip()
        if v_clean not in VALID_MODES:
            raise ValueError(f"Invalid mode '{v}'. Must be one of: {sorted(VALID_MODES)}")
        return v_clean

    @field_validator("api_key_env_name")
    @classmethod
    def validate_env_name(cls, v: str | None) -> str | None:
        return _reject_raw_secret_env_name(v)


class UpdateTargetRequest(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    endpoint: Optional[str] = None
    model: Optional[str] = None
    api_key_env_name: Optional[str] = None
    api_key: Optional[str] = None
    mode: Optional[str] = None
    params: Optional[Dict[str, Any]] = None

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v_clean = v.lower().strip()
            if v_clean not in VALID_TYPES:
                raise ValueError(f"Invalid target type '{v}'. Must be one of: {sorted(VALID_TYPES)}")
            return v_clean
        return v

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v_clean = v.lower().strip()
            if v_clean not in VALID_MODES:
                raise ValueError(f"Invalid mode '{v}'. Must be one of: {sorted(VALID_MODES)}")
            return v_clean
        return v

    @field_validator("api_key_env_name")
    @classmethod
    def validate_env_name(cls, v: Optional[str]) -> Optional[str]:
        return _reject_raw_secret_env_name(v)


class TestTargetRequest(BaseModel):
    target_id: Optional[str] = Field(default=None, description="Existing persisted target ID to test")
    target_ref: Optional[str] = Field(default=None, description="Direct target URI (e.g. 'mock', 'litellm:llama3.2:1b')")
    type: Optional[str] = Field(default=None, description="Target connector type (mock, litellm, anythingllm)")
    endpoint: Optional[str] = Field(default=None, description="Target endpoint URL")
    model: Optional[str] = Field(default=None, description="Target model identifier")
    api_key_env_name: Optional[str] = Field(default=None, description="API key environment variable name")
    api_key: Optional[str] = Field(default=None, description="Direct API key (passed at test time, not stored)")
    params: Dict[str, Any] = Field(default_factory=dict, description="Target connector configuration parameters")



@router.post("", status_code=status.HTTP_201_CREATED)
async def create_target(req: TargetModel) -> Dict[str, Any]:
    """
    Create and persist a new target configuration.
    If api_key is provided directly, inject it into the process environment
    under an auto-generated env variable name for this target session.
    """
    target_id = f"tgt-{uuid.uuid4().hex[:8]}"
    target_data = req.model_dump()
    target_data["target_id"] = target_id

    # Pass direct api_key to storage as _api_key_raw — storage will encrypt it
    direct_key = target_data.pop("api_key", None)
    if direct_key and direct_key.strip():
        target_data["_api_key_raw"] = direct_key.strip()

    run_manager.storage.save_target(target_data)
    persisted = run_manager.storage.get_target(target_id)
    return redact_secrets(persisted or target_data)


@router.get("")
async def list_targets() -> Dict[str, Any]:
    """
    List all persisted targets. If no targets exist in storage, creates a default Mock target.
    """
    stored_targets = run_manager.storage.list_targets()
    if not stored_targets:
        default_target = {
            "target_id": "tgt-mock-default",
            "name": "Deterministic Offline Mock Target",
            "type": "mock",
            "endpoint": None,
            "model": "mock-v1",
            "api_key_env_name": None,
            "mode": "model",
            "params": {"simulated_latency_ms": 5.0},
        }
        run_manager.storage.save_target(default_target)
        stored_targets = [default_target]
    return {"targets": redact_secrets(stored_targets)}


@router.get("/{target_id}")
async def get_target(target_id: str) -> Dict[str, Any]:
    """Retrieve details for a single target."""
    target = run_manager.storage.get_target(target_id)
    if not target:
        raise HTTPException(status_code=404, detail=f"Target '{target_id}' not found.")
    return redact_secrets(target)


@router.put("/{target_id}")
async def update_target(target_id: str, req: UpdateTargetRequest) -> Dict[str, Any]:
    """Update an existing target configuration."""
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    # Pass direct api_key to storage as _api_key_raw for encrypted persistence
    direct_key = updates.pop("api_key", None)
    if direct_key and direct_key.strip():
        updates["_api_key_raw"] = direct_key.strip()
    updated = run_manager.storage.update_target(target_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Target '{target_id}' not found.")
    return redact_secrets(updated)


@router.delete("/{target_id}", status_code=status.HTTP_200_OK)
async def delete_target(target_id: str) -> Dict[str, Any]:
    """Delete a target configuration."""
    success = run_manager.storage.delete_target(target_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Target '{target_id}' not found.")
    return {"deleted": True, "target_id": target_id}


@router.post("/test")
async def test_target_connection(req: TestTargetRequest) -> Dict[str, Any]:
    """
    Test target model connection without sending adversarial payloads.
    Supports either target_id lookup or inline target_ref & parameters.
    """
    try:
        target_ref = req.target_ref
        params = dict(req.params)

        if req.target_id:
            # get_target() automatically decrypts api_key_enc and restores it into os.environ
            stored = run_manager.storage.get_target(req.target_id)
            if not stored:
                raise HTTPException(status_code=404, detail=f"Target '{req.target_id}' not found.")
            target_type = stored.get("type", "mock")
            if target_type == "mock":
                target_ref = "mock"
            elif target_type == "litellm":
                target_ref = f"litellm:{stored.get('model', 'default')}"
            elif target_type == "anythingllm":
                target_ref = f"anythingllm:{stored.get('model', 'default')}"

            # Resolve API key — try env var first, then decrypt directly from DB
            env_var = stored.get("api_key_env_name")
            if env_var and env_var in os.environ:
                params["api_key"] = os.environ[env_var]
            elif stored.get("api_key_enc"):
                # Fallback: decrypt directly (handles case where env restore failed)
                from framework.core.storage.sqlite_storage import _decrypt_key
                decrypted = _decrypt_key(stored["api_key_enc"])
                if decrypted:
                    params["api_key"] = decrypted
                    if env_var:
                        os.environ[env_var] = decrypted  # restore for future calls

            if stored.get("endpoint"):
                params["api_base"] = stored.get("endpoint")
                params["base_url"] = stored.get("endpoint")
            if stored.get("params"):
                params.update(stored["params"])
        elif req.type:
            if req.type == "mock":
                target_ref = "mock"
            elif req.type == "litellm":
                target_ref = f"litellm:{req.model or 'mock'}"
                if req.endpoint:
                    params["api_base"] = req.endpoint
            elif req.type == "anythingllm":
                # Model field holds the workspace slug; endpoint holds the base URL.
                slug = (req.model or req.endpoint or "").strip()
                target_ref = f"anythingllm:{slug}"
                if req.endpoint and req.endpoint.startswith("http"):
                    params["base_url"] = req.endpoint

            # Prefer direct api_key over env var lookup
            if req.api_key and req.api_key.strip():
                params["api_key"] = req.api_key.strip()
            elif req.api_key_env_name and req.api_key_env_name in os.environ:
                params["api_key"] = os.environ[req.api_key_env_name]

        if not target_ref:
            target_ref = "mock"

        connector = create_target_connector(target_ref, params=params)
        res = connector.test_connection()

        return redact_secrets(res)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Target connection test failed: {str(e)}",
        )
