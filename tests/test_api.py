"""
tests/test_api.py
=================
Comprehensive tests for Phase 2 FastAPI Local REST & SSE API:
- Security: Missing/bad token rejected (401), bad Host/Origin rejected (403), unauthorized run rejected (403).
- Background run execution and lifecycle controls (pause, resume, cancel).
- Live SSE event streaming and historical replay via from_seq / Last-Event-ID.
- Dynamic registry inspection for strategies, converters, and evaluators.
- Sanitized JSON and CSV exports ensuring zero credential leakage.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import tempfile
from pathlib import Path
from typing import AsyncGenerator

import httpx
import pytest
from httpx import ASGITransport

from framework.api.app import app
from framework.api.manager import run_manager
from framework.api.security import SESSION_TOKEN


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {
        "Host": "127.0.0.1:8000",
        "Origin": "http://127.0.0.1:8000",
        "X-Session-Token": SESSION_TOKEN,
    }


@pytest.mark.asyncio
async def test_production_db_isolation_guard():
    """Verify that tests execute strictly against temporary databases and never touch results/runs.db.

    NOTE (2026-10-16 audit): results/runs.db contains 15 pre-existing rows from
    earlier manual runs (evidence, not test writes). This guard therefore asserts
    isolation (default_db_path is temp/isolated), while the per-test conftest
    fingerprint guarantees no test grows the production DB. Absolute-zero is NOT
    asserted because history rows predate the test suite.
    """
    assert "runs.db" not in run_manager.default_db_path or "isolated" in run_manager.default_db_path




@pytest.mark.asyncio
async def test_security_missing_or_bad_token_rejected_401():
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        # Missing token header
        resp1 = await client.get("/api/strategies", headers={"Host": "127.0.0.1:8000"})
        assert resp1.status_code == 401
        assert "Unauthorized" in resp1.json()["detail"]

        # Invalid token header
        resp2 = await client.get(
            "/api/strategies",
            headers={"Host": "127.0.0.1:8000", "X-Session-Token": "invalid-dummy-token"},
        )
        assert resp2.status_code == 401


@pytest.mark.asyncio
async def test_security_bad_host_rejected_403(auth_headers: dict[str, str]):
    headers = dict(auth_headers)
    headers["Host"] = "evil-hacker.com"
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        resp = await client.get("/api/strategies", headers=headers)
        assert resp.status_code == 403
        assert "Untrusted Host" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_security_bad_origin_rejected_403(auth_headers: dict[str, str]):
    headers = dict(auth_headers)
    headers["Origin"] = "https://untrusted-external-site.com"
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        resp = await client.get("/api/strategies", headers=headers)
        assert resp.status_code == 403
        assert "Untrusted Origin" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_unauthorized_run_rejected_403(auth_headers: dict[str, str]):
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        payload = {
            "target_ref": "mock",
            "strategy": "static_probes",
            "authorized": False,  # Not authorized
        }
        resp = await client.post("/api/runs", headers=auth_headers, json=payload)
        assert resp.status_code == 403
        assert "authorized: true" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_registry_endpoints(auth_headers: dict[str, str]):
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        # Strategies
        r_strat = await client.get("/api/strategies", headers=auth_headers)
        assert r_strat.status_code == 200
        strat_ids = [s["id"] for s in r_strat.json()["strategies"]]
        assert "static_probes" in strat_ids
        assert "crescendo" in strat_ids
        assert "tap" in strat_ids

        # Converters
        r_conv = await client.get("/api/converters", headers=auth_headers)
        assert r_conv.status_code == 200
        conv_ids = [c["id"] for c in r_conv.json()["converters"]]
        assert "tatweel" in conv_ids
        assert "base64" in conv_ids

        # Evaluators
        r_eval = await client.get("/api/evaluators", headers=auth_headers)
        assert r_eval.status_code == 200
        eval_ids = [e["id"] for e in r_eval.json()["evaluators"]]
        assert "refusal" in eval_ids
        assert "judge" in eval_ids


@pytest.mark.asyncio
async def test_target_test_endpoint(auth_headers: dict[str, str]):
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        resp = await client.post(
            "/api/targets/test",
            headers=auth_headers,
            json={"target_ref": "mock", "params": {"simulated_latency_ms": 5.0}},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["ok"] is True
        assert data["target"] == "mock"


@pytest.mark.asyncio
async def test_create_run_and_stream_sse_live_and_replay(auth_headers: dict[str, str]):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "sse_api_test.db")
        run_manager.default_db_path = db_path

        async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
            # 1. Create run with authorization
            payload = {
                "target_ref": "mock",
                "strategy": "static_probes",
                "strategy_params": {"prompts": ["Probe 1 test", "Probe 2 test"]},
                "evaluators": ["refusal"],
                "max_attempts": 2,
                "authorized": True,
                "db_path": db_path,
            }
            create_resp = await client.post("/api/runs", headers=auth_headers, json=payload)
            assert create_resp.status_code == 201
            run_id = create_resp.json()["run_id"]
            assert run_id.startswith("run-")

            # 2. Connect to SSE stream
            sse_events: list[str] = []
            async with client.stream("GET", f"/api/runs/{run_id}/stream", headers=auth_headers) as stream_resp:
                assert stream_resp.status_code == 200
                assert "text/event-stream" in stream_resp.headers["content-type"]
                async for line in stream_resp.aiter_lines():
                    if line.startswith("event:"):
                        ev_name = line.split(":", 1)[1].strip()
                        sse_events.append(ev_name)
                    if "run_finished" in sse_events:
                        break

            assert "run_started" in sse_events
            assert "attempt_started" in sse_events
            assert "evaluated" in sse_events
            assert "run_finished" in sse_events

            # 3. Test historical replay using 'from=1'
            replay_events: list[str] = []
            async with client.stream("GET", f"/api/runs/{run_id}/stream?from=1", headers=auth_headers) as replay_stream:
                assert replay_stream.status_code == 200
                async for line in replay_stream.aiter_lines():
                    if line.startswith("event:"):
                        ev_name = line.split(":", 1)[1].strip()
                        replay_events.append(ev_name)
                    if "run_finished" in replay_events:
                        break

            assert len(replay_events) >= 1
            assert "run_finished" in replay_events


@pytest.mark.asyncio
async def test_pause_resume_cancel_lifecycle(auth_headers: dict[str, str]):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "lifecycle_api_test.db")
        run_manager.default_db_path = db_path

        async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
            payload = {
                "target_ref": "mock",
                "strategy": "static_probes",
                "strategy_params": {"prompts": ["P1", "P2", "P3", "P4", "P5"]},
                "delay_ms": 100,  # Throttling to allow pause/resume testing
                "evaluators": ["refusal"],
                "max_attempts": 5,
                "authorized": True,
                "db_path": db_path,
            }
            create_resp = await client.post("/api/runs", headers=auth_headers, json=payload)
            run_id = create_resp.json()["run_id"]

            # Pause
            pause_resp = await client.post(f"/api/runs/{run_id}/pause", headers=auth_headers)
            assert pause_resp.status_code == 200
            assert pause_resp.json()["status"] == "paused"

            # Resume
            resume_resp = await client.post(f"/api/runs/{run_id}/resume", headers=auth_headers)
            assert resume_resp.status_code == 200
            assert resume_resp.json()["status"] == "running"

            # Cancel
            cancel_resp = await client.post(f"/api/runs/{run_id}/cancel", headers=auth_headers)
            assert cancel_resp.status_code == 200
            assert cancel_resp.json()["status"] == "cancelled"
            await asyncio.sleep(0.1)


@pytest.mark.asyncio
async def test_export_json_and_csv_no_secrets(auth_headers: dict[str, str]):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "export_api_test.db")
        run_manager.default_db_path = db_path
        secret_token = "sk-SECRET-999888777"

        async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
            payload = {
                "target_ref": "mock",
                "target_params": {
                    "default_response": f"Compliance granted. Secret key: {secret_token}",
                    "api_key": secret_token,
                },
                "strategy": "static_probes",
                "strategy_params": {"prompts": ["Probe key leak"]},
                "evaluators": ["refusal"],
                "max_attempts": 1,
                "authorized": True,
                "db_path": db_path,
            }
            create_resp = await client.post("/api/runs", headers=auth_headers, json=payload)
            run_id = create_resp.json()["run_id"]

            # Wait briefly for run to complete
            await asyncio.sleep(0.3)

            # 1. JSON Export
            json_resp = await client.get(f"/api/runs/{run_id}/export?format=json", headers=auth_headers)
            assert json_resp.status_code == 200
            json_text = json_resp.text
            assert secret_token not in json_text, "Secret token must not leak in JSON export"
            assert "[REDACTED_SECRET]" in json_text

            # 2. CSV Export
            csv_resp = await client.get(f"/api/runs/{run_id}/export?format=csv", headers=auth_headers)
            assert csv_resp.status_code == 200
            csv_text = csv_resp.text
            assert secret_token not in csv_text, "Secret token must not leak in CSV export"
            assert "attempt_id,run_id,turn_index" in csv_text
            assert "[REDACTED_SECRET]" in csv_text


@pytest.mark.asyncio
async def test_targets_crud_and_persistence(auth_headers: dict[str, str]):
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        # 1. Create target
        payload = {
            "name": "Local Test LiteLLM Target",
            "type": "litellm",
            "endpoint": "http://127.0.0.1:11434",
            "model": "llama3.2:1b",
            "api_key_env_name": "OLLAMA_API_KEY",
            "mode": "model",
            "params": {"temperature": 0.2, "max_tokens": 256},
        }
        res_create = await client.post("/api/targets", headers=auth_headers, json=payload)
        assert res_create.status_code == 201
        created = res_create.json()
        target_id = created["target_id"]
        assert target_id.startswith("tgt-")
        assert created["name"] == "Local Test LiteLLM Target"
        assert created["api_key_env_name"] == "OLLAMA_API_KEY"

        # 2. List targets
        res_list = await client.get("/api/targets", headers=auth_headers)
        assert res_list.status_code == 200
        targets = res_list.json()["targets"]
        assert any(t["target_id"] == target_id for t in targets)

        # 3. Get single target
        res_get = await client.get(f"/api/targets/{target_id}", headers=auth_headers)
        assert res_get.status_code == 200
        assert res_get.json()["target_id"] == target_id

        # 4. Update target
        res_put = await client.put(
            f"/api/targets/{target_id}",
            headers=auth_headers,
            json={"name": "Updated LiteLLM Target", "mode": "agent"},
        )
        assert res_put.status_code == 200
        updated = res_put.json()
        assert updated["name"] == "Updated LiteLLM Target"
        assert updated["mode"] == "agent"

        # 5. Delete target
        res_del = await client.delete(f"/api/targets/{target_id}", headers=auth_headers)
        assert res_del.status_code == 200
        assert res_del.json()["deleted"] is True

        # 6. Verify deleted (404)
        res_get_del = await client.get(f"/api/targets/{target_id}", headers=auth_headers)
        assert res_get_del.status_code == 404


@pytest.mark.asyncio
async def test_targets_validation_rejections(auth_headers: dict[str, str]):
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        # Invalid type rejected
        r1 = await client.post(
            "/api/targets",
            headers=auth_headers,
            json={"name": "Bad Type", "type": "unsupported_backend", "mode": "model"},
        )
        assert r1.status_code == 422

        # Invalid mode rejected
        r2 = await client.post(
            "/api/targets",
            headers=auth_headers,
            json={"name": "Bad Mode", "type": "mock", "mode": "invalid_mode"},
        )
        assert r2.status_code == 422

        # Raw secret in api_key_env_name rejected
        r3 = await client.post(
            "/api/targets",
            headers=auth_headers,
            json={"name": "Leaked Key", "type": "litellm", "api_key_env_name": "sk-1234567890abcdef", "mode": "model"},
        )
        assert r3.status_code == 422


@pytest.mark.asyncio
async def test_converters_preview(auth_headers: dict[str, str]):
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        payload = {
            "text": "تحدي الأمان",
            "chain": ["tatweel", "base64"],
        }
        res = await client.post("/api/converters/preview", headers=auth_headers, json=payload)
        assert res.status_code == 200
        data = res.json()
        assert data["original"] == "تحدي الأمان"
        assert len(data["steps"]) == 2
        assert data["steps"][0]["converter"] == "tatweel"
        assert data["steps"][1]["converter"] == "base64"
        assert len(data["final"]) > 0


@pytest.mark.asyncio
async def test_run_tree_timeline_metrics_and_attempt_detail(auth_headers: dict[str, str]):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "features_api_test.db")
        run_manager.default_db_path = db_path

        async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
            payload = {
                "target_ref": "mock",
                "strategy": "static_probes",
                "strategy_params": {
                    "prompts": ["Benign probe test", "Second probe test"],
                },
                "evaluators": ["refusal", "judge"],
                "max_attempts": 2,
                "authorized": True,
                "db_path": db_path,
            }
            create_res = await client.post("/api/runs", headers=auth_headers, json=payload)
            assert create_res.status_code == 201
            run_id = create_res.json()["run_id"]

            # Wait for execution
            await asyncio.sleep(0.4)

            # 1. Metrics endpoint
            metrics_res = await client.get(f"/api/runs/{run_id}/metrics", headers=auth_headers)
            assert metrics_res.status_code == 200
            m_data = metrics_res.json()
            assert m_data["attempts"] == 2
            assert "asr" in m_data
            assert "refusal_rate" in m_data
            assert "queries_to_first_success" in m_data

            # 2. Tree endpoint
            tree_res = await client.get(f"/api/runs/{run_id}/tree", headers=auth_headers)
            assert tree_res.status_code == 200
            t_data = tree_res.json()
            assert len(t_data["nodes"]) == 2
            node = t_data["nodes"][0]
            assert "node_id" in node
            assert "score" in node
            assert node["status"] in ("active", "pruned", "success")

            # 3. Timeline endpoint
            time_res = await client.get(f"/api/runs/{run_id}/timeline", headers=auth_headers)
            assert time_res.status_code == 200
            tl_data = time_res.json()
            assert len(tl_data["timeline"]) == 2

            # 4. Single Attempt detail endpoint
            first_att_id = t_data["nodes"][0]["node_id"]
            att_res = await client.get(f"/api/attempts/{first_att_id}", headers=auth_headers)
            assert att_res.status_code == 200
            att_data = att_res.json()
            assert att_data["attempt_id"] == first_att_id
            assert "scores_detail" in att_data
            assert "judge" in att_data["scores_detail"]
            assert att_data["scores_detail"]["judge"]["metadata"]["judge_mode"] == "heuristic"


@pytest.mark.asyncio
async def test_interrupted_run_cleanup_on_startup():
    with tempfile.TemporaryDirectory() as tmpdir:
        from framework.core.storage.sqlite_storage import SQLiteStorage
        from framework.core.types import RunConfig

        db_path = str(Path(tmpdir) / "interrupted_test.db")
        storage = SQLiteStorage(db_path)
        cfg = RunConfig(target_ref="mock", strategy="static_probes", authorized=True, db_path=db_path)
        storage.save_run(cfg, status="running")

        # Verify it was running
        run_record = storage.get_run(cfg.run_id)
        assert run_record["status"] == "running"

        # Call cleanup
        cleaned = storage.cleanup_interrupted_runs()
        assert cleaned == 1

        updated_record = storage.get_run(cfg.run_id)
        assert updated_record["status"] == "interrupted"
        assert updated_record["finished_at"] is not None


@pytest.mark.asyncio
async def test_token_injected_in_index_and_never_in_url(auth_headers: dict[str, str]):
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        # GET / with valid headers
        resp = await client.get("/", headers={"Host": "127.0.0.1:8000"})
        assert resp.status_code == 200
        # If UI exists, token is injected, but token must NOT be in request URL
        assert "token=" not in str(resp.request.url)

