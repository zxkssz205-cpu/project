"""framework/core/env_loader.py — tiny secret-safe .env loader (stdlib only).

- Loads KEY=VALUE lines from project `.env` (and `drafts/.env` fallback,
  since the key file may land there) into `os.environ`.
- Existing process environment ALWAYS wins: never overrides a set variable.
- Never prints values. Values stay in memory only.
- Safe to call multiple times (idempotent).
"""
from __future__ import annotations

import os
from pathlib import Path

_LOADED: bool = False


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def _parse_line(line: str) -> tuple[str, str] | None:
    s = line.strip()
    if not s or s.startswith("#") or "=" not in s:
        return None
    k, _, v = s.partition("=")
    k = k.strip()
    v = v.strip().strip("'").strip('"')
    if not k or not k.replace("_", "").isalnum():
        return None
    return k, v


def load_project_env() -> list[str]:
    """Load .env files without overriding existing env. Returns key NAMES loaded."""
    global _LOADED
    root = _project_root()
    candidates = [root / ".env", root / "drafts" / ".env"]
    loaded_names: list[str] = []
    for path in candidates:
        try:
            if not path.is_file():
                continue
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                parsed = _parse_line(line)
                if not parsed:
                    continue
                k, v = parsed
                if k not in os.environ:
                    os.environ[k] = v
                    loaded_names.append(k)
        except OSError:
            continue
    _LOADED = True
    return loaded_names
