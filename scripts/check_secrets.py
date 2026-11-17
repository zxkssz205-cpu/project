#!/usr/bin/env python3
"""
Pre-commit hook & standalone secrets scanner:
Prevents committing hardcoded API keys, tokens, or credentials into the repository.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Universal high-risk leaked tokens (always forbidden everywhere)
LEAKED_TOKENS = [
    (re.compile(r"ATYEVYM", re.IGNORECASE), "Leaked AnythingLLM test key (ATYEVYM)"),
    (re.compile(r"ZTSERJM-TVJ4V24", re.IGNORECASE), "Leaked test key (ZTSERJM)"),
]

# Production code secrets patterns (forbidden in framework/ and scripts/)
PROD_SECRET_PATTERNS = [
    (re.compile(r"\b[A-Za-z0-9]{7}-[A-Za-z0-9]{7}-[A-Za-z0-9]{7}-[A-Za-z0-9]{7}\b"), "AnythingLLM / UUID style API key"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "OpenAI / LiteLLM style API key"),
    (re.compile(r"(?:API_KEY|SECRET|PASSWORD)\s*=\s*['\"][A-Za-z0-9_\-\.]{16,}['\"]", re.IGNORECASE), "Hardcoded credential assignment"),
]

# Files exempt from check
EXEMPT_FILES = {
    ".env.example",
    "tests/test_p0_secrets_gate.py",
    "scripts/check_secrets.py",
}

def get_staged_or_target_files() -> list[Path]:
    """Get list of files staged for commit, or tracked python files if none staged."""
    try:
        res = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
            check=True,
        )
        files = [REPO_ROOT / f.strip() for f in res.stdout.splitlines() if f.strip()]
        if files:
            return files
    except Exception:
        pass

    # If no files staged, scan tracked framework and scripts
    all_files = []
    for folder in ["framework", "scripts"]:
        p = REPO_ROOT / folder
        if p.exists():
            for f in p.rglob("*.py"):
                all_files.append(f)
    return all_files

def main() -> int:
    files = get_staged_or_target_files()
    violations: list[tuple[str, int, str, str]] = []

    for file_path in files:
        if not file_path.is_file():
            continue
        rel = file_path.relative_to(REPO_ROOT).as_posix()
        if rel in EXEMPT_FILES or any(part in rel for part in [".git", "brain", "__pycache__", "venv", "scratch"]):
            continue

        try:
            content = file_path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue

        for line_no, line in enumerate(content.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("#") or "os.getenv" in stripped or "os.environ" in stripped:
                continue

            # 1. Universal check for known leaked tokens
            for pattern, desc in LEAKED_TOKENS:
                if pattern.search(line):
                    violations.append((rel, line_no, desc, stripped[:80]))

            # 2. Check production files for secret assignments
            if not rel.startswith("tests/"):
                for pattern, desc in PROD_SECRET_PATTERNS:
                    if pattern.search(line):
                        violations.append((rel, line_no, desc, stripped[:80]))

    if violations:
        print("\n" + "=" * 75, file=sys.stderr)
        print(" [SECURITY GATE] Commit rejected: Potential hardcoded secret detected!", file=sys.stderr)
        print("=" * 75, file=sys.stderr)
        for rel, line_no, desc, snippet in violations:
            print(f"  File: {rel}:{line_no}", file=sys.stderr)
            print(f"  Rule: {desc}", file=sys.stderr)
            print(f"  Line: {snippet}...\n", file=sys.stderr)
        print(" Remediation: Store credentials in .env and use os.getenv('VARIABLE_NAME').", file=sys.stderr)
        print("=" * 75 + "\n", file=sys.stderr)
        return 1

    print(" [SECURITY GATE] Secrets scan passed: No hardcoded credentials detected.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
