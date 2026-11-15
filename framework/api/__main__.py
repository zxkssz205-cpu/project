"""
framework/api/__main__.py
=========================
Entry point for running the AI Red-Teaming Web Console and Local API:
python -m framework.api [--port 8000] [--host 127.0.0.1]
"""

import argparse
import sys
import uvicorn

from framework.api.app import app
from framework.api.security import SESSION_TOKEN


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the AI Red-Teaming Framework Web Console & API")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind server on (default: 8000)")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host interface to bind on (default: 127.0.0.1)")
    args = parser.parse_args()

    print("=" * 72)
    print(" AI RED-TEAMING FRAMEWORK - WEB UI CONSOLE & LOCAL API")
    print("=" * 72)
    print(f"  Console URL   : http://{args.host}:{args.port}/")
    print(f"  API Endpoint  : http://{args.host}:{args.port}/api/health")
    print(f"  Session Token : {SESSION_TOKEN}")
    print(f"  Host Binding  : {args.host} only (Strict Localhost Safety)")
    print("  Token Handling: Session token is automatically injected into the served HTML.")
    print("                  No token in URLs or query strings. fetch + ReadableStream for SSE.")
    print("  Note          : No browser window opened automatically.")
    print(f"  Access UI     : Open http://{args.host}:{args.port}/ in your web browser.")
    print("=" * 72)

    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
