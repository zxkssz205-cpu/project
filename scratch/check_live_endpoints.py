"""P3 live-endpoint probe (READ-ONLY, no side effects).

Checks whether a real local model endpoint is actually reachable:
  1. Ollama        http://127.0.0.1:11434/api/tags
  2. AnythingLLM   http://localhost:3001/api/v1/auth (no key needed for reachability check)
  3. LiteLLM proxy http://127.0.0.1:4000/v1/models

Per user condition 1: if nothing is reachable, E2E is NOT done and the exact
blocker is written to results/live_e2e_blocker.txt. No faking.
"""
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROBES = {
    "ollama_tags": "http://127.0.0.1:11434/api/tags",
    "anythingllm_auth_ping": "http://localhost:3001/api/v1/auth",
    "litellm_models": "http://127.0.0.1:4000/v1/models",
}


def probe(name: str, url: str, timeout: int = 5) -> dict:
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(400).decode("utf-8", errors="replace")
        return {"name": name, "url": url, "reachable": True,
                "http_status": resp.status, "preview": body[:200]}
    except Exception as exc:  # noqa: BLE001 - probe must never raise
        return {"name": name, "url": url, "reachable": False,
                "error": f"{type(exc).__name__}: {exc}"}


def main() -> int:
    results = [probe(n, u) for n, u in PROBES.items()]
    live = [r for r in results if r["reachable"]]
    lines = [
        "P3 live-endpoint probe (read-only)",
        f"checked_utc: {datetime.now(timezone.utc).isoformat()}",
    ]
    for r in results:
        if r["reachable"]:
            lines.append(f"[REACHABLE] {r['name']} {r['url']} -> HTTP {r['http_status']} :: {r['preview']}")
        else:
            lines.append(f"[BLOCKED] {r['name']} {r['url']} :: {r['error']}")
    if live:
        names = ", ".join(r["name"] for r in live)
        lines.append(f"VERDICT: live endpoint(s) available: {names} — E2E may proceed against real model.")
    else:
        lines.append(
            "VERDICT: NO live local endpoint reachable. "
            "BLOCKER: neither Ollama (:11434) nor AnythingLLM (:3001) nor LiteLLM proxy (:4000) "
            "accepted a connection from this machine. "
            "Per user condition 1, live E2E is NOT done and NOT faked. "
            "To unblock: start Ollama (`ollama serve` + `ollama pull <model>`) or AnythingLLM Desktop "
            "and set the matching env (e.g. ANYTHINGLLM_API_KEY + workspace slug), then re-run this probe."
        )
    text = "\n".join(lines) + "\n"
    print(text)
    Path("results/live_e2e_blocker.txt").write_text(text, encoding="utf-8")
    print("[wrote results/live_e2e_blocker.txt]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
