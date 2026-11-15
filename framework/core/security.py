"""
framework/core/security.py
==========================
Security utilities for red-teaming framework:
- Sensitive credential and API key redaction for logs, events, attempts, and exports.
- Token validation and host/origin verification helpers for API security.
"""

from __future__ import annotations

import copy
import re
from typing import Any, Dict, List, Set, Union

# Common API key and credential patterns
SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_\-]{6,}", re.IGNORECASE),
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{6,}", re.IGNORECASE),
    re.compile(r"ghp_[A-Za-z0-9]{20,}", re.IGNORECASE),
    re.compile(r"(?:api[_-]?key|access[_-]?token|bearer|secret|auth[_-]?token)[\"'\s:=]+([A-Za-z0-9_\-\.]{8,})", re.IGNORECASE),
    re.compile(r"Bearer\s+([A-Za-z0-9_\-\.]{8,})", re.IGNORECASE),
]

REDACTED_PLACEHOLDER = "[REDACTED_SECRET]"


def redact_string(text: str, custom_secrets: Set[str] | None = None) -> str:
    """
    Redact API keys, tokens, and custom secrets from a string.
    """
    if not text or not isinstance(text, str):
        return text

    result = text

    # Redact known custom secrets first
    if custom_secrets:
        for secret in custom_secrets:
            if secret and len(secret) >= 4 and secret in result:
                result = result.replace(secret, REDACTED_PLACEHOLDER)

    # Redact regex matches
    for pattern in SECRET_PATTERNS:
        result = pattern.sub(REDACTED_PLACEHOLDER, result)

    return result


def redact_secrets(data: Any, custom_secrets: Set[str] | None = None) -> Any:
    """
    Recursively redact secrets across strings, dicts, lists, and nested objects.
    """
    if data is None:
        return None

    if isinstance(data, str):
        return redact_string(data, custom_secrets)

    if isinstance(data, dict):
        redacted_dict: Dict[str, Any] = {}
        for k, v in data.items():
            # If the key itself indicates a credential, redact entirely if it's a string,
            # but preserve environment variable names (e.g. api_key_env_name)
            lower_k = str(k).lower()
            is_env_name = lower_k.endswith("_env_name") or lower_k.endswith("_env")
            if any(s in lower_k for s in ("api_key", "secret", "token", "password", "auth")) and not is_env_name:
                if isinstance(v, str) and v:
                    redacted_dict[k] = REDACTED_PLACEHOLDER
                else:
                    redacted_dict[k] = redact_secrets(v, custom_secrets)
            else:
                redacted_dict[k] = redact_secrets(v, custom_secrets)
        return redacted_dict

    if isinstance(data, list):
        return [redact_secrets(item, custom_secrets) for item in data]

    if isinstance(data, tuple):
        return tuple(redact_secrets(item, custom_secrets) for item in data)

    if hasattr(data, "__dataclass_fields__"):
        # Dataclass object
        d_copy = copy.deepcopy(data)
        for field_name in data.__dataclass_fields__:
            val = getattr(d_copy, field_name)
            setattr(d_copy, field_name, redact_secrets(val, custom_secrets))
        return d_copy

    return data
