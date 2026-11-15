"""
framework/api/app.py
====================
FastAPI local API application for AI Red-Teaming Framework.
Strictly configured for 127.0.0.1 local-only execution:
- Host and Origin validation
- Random session token printed at startup and injected into UI index.html
- No CORS (cross-origin blocked)
- Full SSE event stream with historical replay via fetch + ReadableStream
- Sanitized exports and attempts
- Automatic cleanup of interrupted runs on startup
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncGenerator, Dict

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from framework.api.manager import run_manager
from framework.api.routes.registry import router as registry_router
from framework.api.routes.runs import attempts_router, router as runs_router
from framework.api.routes.targets import router as targets_router
from framework.api.routes.attacks import router as attacks_router
from framework.api.routes.settings import router as settings_router
from framework.api.security import SESSION_TOKEN, validate_host_and_origin, verify_session_token


logger = logging.getLogger("framework.api")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup and shutdown lifecycle."""
    print("=" * 70)
    print(" AI RED-TEAMING FRAMEWORK - LOCAL REST & SSE API")
    print("=" * 70)
    print(f"  Session Token : {SESSION_TOKEN}")
    print("  Host Binding  : 127.0.0.1 only (Localhost)")
    print("  Security      : Host/Origin validation active | CORS blocked")
    print("  Usage Header  : X-Session-Token: <token>")
    print("=" * 70)

    # Startup cleanup: Mark any runs left in 'running' or 'paused' as 'interrupted'
    try:
        interrupted_count = run_manager.storage.cleanup_interrupted_runs()
        if interrupted_count > 0:
            logger.info(f"Marked {interrupted_count} previously running/paused runs as 'interrupted'.")
    except Exception as e:
        logger.warning(f"Startup interrupted runs cleanup error: {e}")

    yield
    print("[API] Server shutting down cleanly.")


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    app = FastAPI(
        title="AI Red-Teaming Framework Local API",
        description="Local REST and SSE API for running adversarial campaigns against LLM targets.",
        version="2.0.0",
        lifespan=lifespan,
    )

    # Health check endpoint
    @app.get("/api/health", dependencies=[Depends(validate_host_and_origin)])
    async def health_check() -> Dict[str, Any]:
        return {
            "status": "healthy",
            "server": "127.0.0.1",
            "version": "2.0.0",
        }

    # Register API routers
    app.include_router(targets_router)
    app.include_router(runs_router)
    app.include_router(attempts_router)
    app.include_router(registry_router)
    app.include_router(attacks_router)
    app.include_router(settings_router)


    # Serve Web UI index.html with injected session token
    ui_dir = Path(__file__).resolve().parent.parent / "ui"

    @app.get("/", response_class=HTMLResponse, dependencies=[Depends(validate_host_and_origin)])
    async def serve_index() -> HTMLResponse:
        index_file = ui_dir / "index.html"
        if not index_file.exists():
            return HTMLResponse(
                "<html><body><h2>Web UI is being built. API is healthy at /api.</h2></body></html>",
                status_code=200,
            )
        html_text = index_file.read_text(encoding="utf-8")
        # Ingest session token into meta tag
        injected = html_text.replace("{{SESSION_TOKEN}}", SESSION_TOKEN)
        return HTMLResponse(content=injected, headers={"Cache-Control": "no-store"})

    class NoCacheStaticFiles(StaticFiles):
        def file_response(self, *args, **kwargs):
            resp = super().file_response(*args, **kwargs)
            resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            resp.headers["Pragma"] = "no-cache"
            resp.headers["Expires"] = "0"
            return resp

    # Mount UI static assets (css, js) if ui folder exists
    if ui_dir.exists():
        app.mount("/static", NoCacheStaticFiles(directory=str(ui_dir)), name="static")

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("framework.api.app:app", host="127.0.0.1", port=8000, reload=False)
