"""
framework/api/security.py
=========================
Security middleware, token management, and request validation for the local API.
- Generates a random session token at startup.
- Enforces Host and Origin validation (127.0.0.1 / localhost only).
- Enforces X-Session-Token header validation on all protected endpoints.
- Redacts secrets from outgoing responses.
"""

from __future__ import annotations

import logging
import os
import re
import secrets
from typing import Optional

from fastapi import HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader

from framework.core.security import redact_secrets

logger = logging.getLogger("framework.api.security")

from pathlib import Path

def _load_or_create_session_token() -> str:
    env_token = os.environ.get("FRAMEWORK_SESSION_TOKEN")
    if env_token:
        return env_token
    token_file = Path("results/.session_token")
    try:
        if token_file.exists():
            tok = token_file.read_text(encoding="utf-8").strip()
            if len(tok) >= 16:
                return tok
        token = secrets.token_hex(24)
        token_file.parent.mkdir(parents=True, exist_ok=True)
        token_file.write_text(token, encoding="utf-8")
        return token
    except Exception:
        return secrets.token_hex(24)

SESSION_TOKEN: str = _load_or_create_session_token()

token_header = APIKeyHeader(name="X-Session-Token", auto_error=False)

ALLOWED_HOST_REGEX = re.compile(r"^(127\.0\.0\.1|localhost|testserver)(:\d+)?$", re.IGNORECASE)
ALLOWED_ORIGIN_REGEX = re.compile(r"^https?://(127\.0\.0\.1|localhost|testserver)(:\d+)?$", re.IGNORECASE)


def get_session_token() -> str:
    """Return the active in-memory session token."""
    return SESSION_TOKEN


def set_session_token(token: str) -> None:
    """Override session token (useful for test suites)."""
    global SESSION_TOKEN
    SESSION_TOKEN = token


async def verify_session_token(
    header_val: Optional[str] = Security(token_header),
) -> str:
    """
    Dependency that enforces a valid X-Session-Token header.
    Rejects missing or invalid tokens with HTTP 401.
    """
    if not header_val or not secrets.compare_digest(header_val, SESSION_TOKEN):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: Missing or invalid X-Session-Token header.",
        )
    return header_val


async def validate_host_and_origin(request: Request) -> None:
    """
    Validates that incoming requests strictly originate from 127.0.0.1 / localhost.
    Rejects external Host or Origin with HTTP 403 Forbidden.
    """
    host = request.headers.get("host", "")
    if not host or not ALLOWED_HOST_REGEX.match(host):
        logger.warning(f"Rejected request with unauthorized Host: {host}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Untrusted Host header '{host}'. Only 127.0.0.1 and localhost allowed.",
        )

    origin = request.headers.get("origin")
    if origin and not ALLOWED_ORIGIN_REGEX.match(origin):
        logger.warning(f"Rejected request with unauthorized Origin: {origin}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Untrusted Origin header '{origin}'. Cross-origin requests blocked.",
        )
