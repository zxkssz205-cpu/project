"""
framework/core/generator/settings.py
====================================
Server-side persistence and resolution for attack-generator server settings.
Stores configuration securely on the server with encrypted credentials.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from framework.core.env_loader import load_project_env
from framework.core.storage.sqlite_storage import _decrypt_key, _encrypt_key
from framework.core.types import utc_now_iso

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_SETTINGS_PATH = REPO_ROOT / "results" / "generator_settings.json"


def load_generator_settings(settings_path: Optional[Path | str] = None) -> Dict[str, Any]:
    """Load and decrypt generator settings from server-side JSON file."""
    path = Path(settings_path or DEFAULT_SETTINGS_PATH)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}

        url = data.get("url", "").strip()
        enc_key = data.get("encrypted_api_key", "")
        raw_key = _decrypt_key(enc_key) if enc_key else data.get("api_key", "")

        return {
            "url": url,
            "api_key": raw_key or "",
            "updated_at": data.get("updated_at"),
            "has_key": bool(raw_key),
        }
    except Exception as exc:
        logger.warning(f"[GeneratorSettings] Failed to load settings from {path}: {exc}")
        return {}


def save_generator_settings(
    url: str,
    api_key: Optional[str] = None,
    settings_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """Save generator settings securely to server-side file."""
    path = Path(settings_path or DEFAULT_SETTINGS_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)

    existing = load_generator_settings(path)
    clean_url = (url or "").strip().rstrip("/")

    # If api_key is None or empty string, preserve existing key if available
    effective_key = api_key.strip() if (api_key and api_key.strip()) else existing.get("api_key", "")

    enc_key = _encrypt_key(effective_key) if effective_key else ""

    payload = {
        "url": clean_url,
        "encrypted_api_key": enc_key,
        "updated_at": utc_now_iso(),
    }

    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp_path.replace(path)

    logger.info(f"[GeneratorSettings] Saved settings to {path} (url={clean_url}, has_key={bool(effective_key)})")

    return {
        "status": "success",
        "url": clean_url,
        "has_key": bool(effective_key),
        "updated_at": payload["updated_at"],
        "source": "server_settings",
    }


def get_generator_config(
    env_path: Optional[str] = None,
    settings_path: Optional[Path | str] = None,
) -> Tuple[str, str, str]:
    """
    Resolve generator (url, api_key, source).
    Priority:
    1. Server settings file (results/generator_settings.json)
    2. .env file fallback (GENERATOR_URL, GENERATOR_API_KEY)
    Returns:
    (url, api_key, source) where source is 'server_settings', 'env', 'hybrid', or 'none'.
    """
    # 1. Try server settings
    server_cfg = load_generator_settings(settings_path)
    url = server_cfg.get("url", "").strip().rstrip("/")
    key = server_cfg.get("api_key", "").strip()

    if url and key:
        return url, key, "server_settings"

    # 2. Try .env fallback
    load_project_env()

    # Also check framework/ui/.env
    ui_env = REPO_ROOT / "framework" / "ui" / ".env"
    if ui_env.exists():
        try:
            for line in ui_env.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip("\"'")
                if k and k not in os.environ:
                    os.environ[k] = v
        except Exception:
            pass

    env_url = (os.environ.get("GENERATOR_URL") or "").strip().rstrip("/")
    env_key = (os.environ.get("GENERATOR_API_KEY") or os.environ.get("API_KEY") or "").strip()

    resolved_url = url or env_url
    resolved_key = key or env_key

    if resolved_url and resolved_key:
        if url and key:
            source = "server_settings"
        elif not url and not key:
            source = "env"
        else:
            source = "hybrid"
        return resolved_url, resolved_key, source

    return resolved_url, resolved_key, "none"

