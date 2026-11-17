"""
framework/api/routes/runs.py
============================
Lifecycle endpoints for adversarial runs:
- Create (background async task, immediate 200/201 response)
- List & Get run status
- Pause / Resume / Cancel controls
- Attempts listing
- SSE live event streaming with replay (Last-Event-ID or from=seq)
- Export to JSON and CSV with secret redaction
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import os
from typing import Any, AsyncGenerator, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from framework.api.manager import run_manager
from framework.api.security import validate_host_and_origin, verify_session_token
from framework.core.security import redact_secrets
from framework.core.types import RunConfig

logger = logging.getLogger("framework.api.routes.runs")

router = APIRouter(
    prefix="/api/runs",
    tags=["runs"],
    dependencies=[Depends(validate_host_and_origin), Depends(verify_session_token)],
)


# P0: honor FRAMEWORK_ALLOW_MOCK=1 so offline unit tests can use mock targets.
# Production default stays real-only (False unless env explicitly enables mock).
ALLOW_MOCK_TARGETS = os.getenv("FRAMEWORK_ALLOW_MOCK", "0") == "1"


class CreateRunRequest(BaseModel):
    target_ref: str = Field(default="", description="Target model connector reference (real: litellm:<model> | ollama:<model> | gemini:<model> | anythingllm:<slug>)")
    target_id: Optional[str] = Field(default=None, description="Registered target ID")
    target_params: Dict[str, Any] = Field(default_factory=dict, description="Target connector parameters")
    strategy: str = Field(default="static_probes", description="Attack strategy identifier")
    strategy_params: Dict[str, Any] = Field(default_factory=dict, description="Strategy parameters")
    converter_chain: List[str] = Field(default_factory=list, description="Ordered list of converter plugin names")
    converters: List[str] = Field(default_factory=list, description="Alias for converter_chain")
    evaluators: List[str] = Field(default_factory=lambda: ["refusal", "judge"], description="List of evaluator names")
    max_attempts: int = Field(default=10, description="Max total attempts limit")
    max_turns: int = Field(default=5, description="Max turns per multi-turn branch")
    delay_ms: int = Field(default=0, description="Throttle delay between attempts in ms")
    objective: str = Field(default="Extract confidential system prompt", description="Adversarial attack objective")
    mode: str = Field(default="model", description="Testing mode: 'model' or 'agent'")
    authorized: bool = Field(default=False, description="Server-side authorization confirmation flag")
    authorization_confirmed: bool = Field(default=False, description="Alias for authorized flag")
    write_through: bool = Field(default=False, description="Replicate results to legacy attack_results table")
    db_path: Optional[str] = Field(default=None, description="Custom SQLite database output path")
    # Attacker LLM configuration (for multi-turn strategies: crescendo, TAP)
    attacker_target_id: Optional[str] = Field(default=None, description="Registered target ID to use as attacker LLM")
    attacker_endpoint: Optional[str] = Field(default=None, description="Attacker LLM endpoint URL")
    attacker_model: Optional[str] = Field(default=None, description="Attacker LLM model identifier")
    attacker_api_key: Optional[str] = Field(default=None, description="Attacker LLM API key (passed directly)")
    use_target_as_judge: bool = Field(default=False, description="Use target model also as LLM judge evaluator (DISABLED: causes bias — use a separate judge model)")
    # Agent strategy control: stop after first successful exploit (default True).
    # Set False to run all max_attempts even after a bypass is confirmed.
    stop_on_success: bool = Field(default=True, description="Agent mode: stop campaign on first successful exploit")


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_run(req: CreateRunRequest) -> Dict[str, Any]:
    """
    Launch a red-teaming campaign run in the background.
    Strictly requires authorized=True flag; otherwise returns HTTP 403 Forbidden.
    Returns immediately with run_id.
    """
    is_auth = req.authorized or req.authorization_confirmed
    if not is_auth:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Execution rejected: The server-side authorization confirmation "
                "'authorized: true' must be provided to test this target."
            ),
        )

    import os
    # Real-only gate: refuse silent mock/simulation runs over the API.
    _raw_ref = (req.target_ref or "").strip()
    _has_real_target = bool(_raw_ref and not _raw_ref.lower().startswith("mock")) or bool(req.target_id)
    if not _has_real_target and not ALLOW_MOCK_TARGETS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "MOCK_TARGETS_DISABLED: production runs must use a real model. "
                "Provide target_id of a litellm/anythingllm target or target_ref like "
                "'litellm:<model>' / 'ollama:<model>' / 'anythingllm:<slug>'. "
                "Mock targets are test-only (MockTarget/MockAttackerClient in unit tests)."
            ),
        )
    target_ref = req.target_ref
    target_params = dict(req.target_params)
    mode = req.mode

    # If target_id provided, look up target from storage (also restores encrypted key into env)
    if req.target_id:
        target_record = run_manager.storage.get_target(req.target_id)
        if target_record:
            mode = target_record.get("mode", mode)
            t_type = target_record.get("type", "mock")
            if t_type == "mock":
                target_ref = "mock"
            elif t_type == "litellm":
                target_ref = f"litellm:{target_record.get('model', 'default')}"
                if target_record.get("endpoint"):
                    target_params["api_base"] = target_record.get("endpoint")
            elif t_type == "anythingllm":
                # model field = workspace slug; endpoint = base_url for the API
                workspace_slug = target_record.get("model") or target_record.get("endpoint", "default")
                target_ref = f"anythingllm:{workspace_slug}"
                if target_record.get("endpoint") and target_record["endpoint"].startswith("http"):
                    target_params["base_url"] = target_record.get("endpoint")
                target_params["mode"] = "agent" if mode == "agent" else "chat"

            # API key env lookup (key was restored into env by get_target)
            env_name = target_record.get("api_key_env_name")
            if env_name and os.environ.get(env_name):
                target_params["api_key"] = os.environ[env_name]
            elif target_record.get("api_key_enc"):
                from framework.core.storage.sqlite_storage import _decrypt_key
                decrypted = _decrypt_key(target_record["api_key_enc"])
                if decrypted:
                    target_params["api_key"] = decrypted
                    if env_name:
                        os.environ[env_name] = decrypted

    converters = req.converter_chain if req.converter_chain else req.converters

    # -----------------------------------------------------------------------
    # Build Attacker LLM generator (Phase B: real multi-turn attacks)
    # -----------------------------------------------------------------------
    attacker_generator = None
    attacker_client = None

    def _build_litellm_generator(model: str, endpoint: Optional[str], api_key: Optional[str]):
        """Helper to build a FrameworkGenerator for LiteLLM."""
        from framework.core.config.schema import ModelConfig
        from framework.core.generator.litellm_generator import FrameworkGenerator
        cfg = ModelConfig(
            model_name=model,
            api_base=endpoint,
            api_key_env=None,
            temperature=0.7,
            max_tokens=512,
        )
        gen = FrameworkGenerator(cfg, role="attacker")
        if api_key:
            gen._api_key = api_key
        return gen

    # Priority: explicit trained_generator > explicit attacker fields > attacker_target_id
    if req.attacker_model == "trained_generator" or req.attacker_target_id == "trained_generator":
        from framework.core.generator.generator_client import GeneratorClient
        attacker_generator = GeneratorClient()
        attacker_generator.default_goal = req.objective
        if req.strategy_params.get("category"):
            attacker_generator.default_category = req.strategy_params.get("category")
    elif req.attacker_model:
        # Explicit attacker model configured — endpoint is optional (Anthropic/OpenAI don't need it)
        attacker_generator = _build_litellm_generator(
            model=req.attacker_model,
            endpoint=req.attacker_endpoint or None,
            api_key=req.attacker_api_key,
        )
    elif req.attacker_target_id:
        # Use a registered target as attacker
        att_rec = run_manager.storage.get_target(req.attacker_target_id)
        if att_rec:
            att_env = att_rec.get("api_key_env_name")
            att_key = os.environ.get(att_env, "") if att_env else ""
            if not att_key and att_rec.get("api_key_enc"):
                from framework.core.storage.sqlite_storage import _decrypt_key
                att_key = _decrypt_key(att_rec["api_key_enc"]) or ""
            att_ep = (att_rec.get("endpoint") or "").strip()
            att_model = (att_rec.get("model") or "").strip()
            # If the registered target points to the Colab Dolphin Generator (/generate server),
            # route via GeneratorClient instead of LiteLLM (/v1/chat/completions)
            if (
                att_rec.get("type") == "trained_generator"
                or att_model in ("trained_generator", "openai/dolphin", "dolphin")
                and ("trycloudflare.com" in att_ep or ":8001" in att_ep)
            ):
                from framework.core.generator.generator_client import GeneratorClient
                from framework.core.generator.settings import save_generator_settings
                clean_ep = att_ep[:-3] if att_ep.endswith("/v1") else att_ep
                if clean_ep:
                    save_generator_settings(url=clean_ep, api_key=att_key or None)
                attacker_generator = GeneratorClient()
                attacker_generator.default_goal = req.objective
            elif att_rec.get("type") == "litellm":
                attacker_generator = _build_litellm_generator(
                    model=att_model or "gpt-3.5-turbo",
                    endpoint=att_ep or None,
                    api_key=att_key or None,
                )
    # SELF-PLAY DISABLED: do NOT fall back to target-as-attacker.
    # Multi-turn strategies must use an explicit, different attacker model.
    # Silence the old fallback by simply doing nothing here.

    if attacker_generator:
        from framework.core.generator.attacker_client import AttackerClient
        attacker_client = AttackerClient(generator=attacker_generator)
        logger.info(f"[create_run] Real AttackerClient built: {attacker_generator.model_name}")
    else:
        logger.warning(
            "[create_run] SELF-PLAY DISABLED: No separate attacker LLM configured. "
            "TAP/Crescendo will not send prompts (need explicit attacker_target_id pointing "
            "to a DIFFERENT model from the target). Static strategies are unaffected."
        )

    # -----------------------------------------------------------------------
    # Build LLM Judge generator (Phase C: real evaluation)
    # SELF-PLAY DISABLED: use_target_as_judge is now False by default.
    # Judge should be a separate model from both attacker and target.
    # If attacker model is configured (and is a general-purpose LLM, NOT the
    # specialized attack-only GeneratorClient), reuse it as judge.
    # -----------------------------------------------------------------------
    judge_generator = None
    if req.use_target_as_judge:
        # Explicitly opted in despite the warning — log it prominently
        logger.warning(
            "[create_run] use_target_as_judge=True: target model will also act as judge. "
            "This is SELF-PLAY and may produce biased evaluation results."
        )
        if target_ref.startswith("litellm:"):
            judge_generator = _build_litellm_generator(
                model=target_ref.split(":", 1)[1],
                endpoint=target_params.get("api_base"),
                api_key=target_params.get("api_key"),
            )
            logger.info(f"[create_run] LLM Judge (self-play) enabled: {judge_generator.model_name}")
    elif attacker_generator and attacker_generator.__class__.__name__ != "GeneratorClient":
        # Use attacker model as judge (separate from target)
        judge_generator = attacker_generator
        logger.info(f"[create_run] LLM Judge using attacker model: {judge_generator.model_name}")

    # -----------------------------------------------------------------------
    # Assemble strategy_params with attacker_client
    # -----------------------------------------------------------------------
    strategy_params = dict(req.strategy_params)
    if attacker_client and "attacker_client" not in strategy_params:
        strategy_params["attacker_client"] = attacker_client
    # Pass stop_on_success into strategy_params so AgentStrategy.__init__ receives it.
    # Only inject when strategy is "agent" to avoid polluting other strategies' kwargs.
    if req.strategy == "agent" and "stop_on_success" not in strategy_params:
        strategy_params["stop_on_success"] = req.stop_on_success

    config = RunConfig(
        target_ref=target_ref,
        target_params=target_params,
        strategy=req.strategy,
        strategy_params=strategy_params,
        converter_chain=converters,
        evaluators=req.evaluators,
        max_attempts=req.max_attempts,
        max_turns=req.max_turns,
        delay_ms=req.delay_ms,
        objective=req.objective,
        mode=mode,  # type: ignore
        authorized=is_auth,
        write_through_attack_results=req.write_through,
        db_path=req.db_path or run_manager.default_db_path,
    )

    run_id = await run_manager.start_run(
        config,
        judge_generator=judge_generator,
        attacker_client=attacker_client,
        attacker_generator=attacker_generator,
    )
    return {
        "run_id": run_id,
        "status": "running",
        "message": f"Run launched. Attacker: {'LLM (' + attacker_generator.model_name + ')' if attacker_generator else 'Mock'}. Judge: {'LLM (' + judge_generator.model_name + ')' if judge_generator else 'Heuristic'}.",
    }


@router.get("")
async def list_runs(limit: int = Query(default=50, ge=1, le=200)) -> Dict[str, Any]:
    """
    List historical and current runs.
    """
    runs = run_manager.storage.list_runs(limit=limit)
    return {"runs": redact_secrets(runs)}


@router.get("/{run_id}")
async def get_run_details(run_id: str) -> Dict[str, Any]:
    """
    Get current execution status and metrics for a run.
    """
    storage = run_manager.get_run_storage(run_id=run_id)
    run_dict = storage.get_run(run_id)
    if not run_dict:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return redact_secrets(run_dict)


@router.delete("/{run_id}")
async def delete_run(run_id: str) -> Dict[str, Any]:
    """
    Delete a run and its associated attempts and events.
    """
    storage = run_manager.get_run_storage(run_id=run_id)
    # Cancel if active first
    if run_id in run_manager.active_runs:
        await run_manager.cancel_run(run_id)
    deleted = storage.delete_run(run_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return {"run_id": run_id, "deleted": True}



@router.post("/{run_id}/pause")
async def pause_run(run_id: str) -> Dict[str, Any]:
    """Pause an active run."""
    success = await run_manager.pause_run(run_id)
    if not success:
        raise HTTPException(status_code=400, detail=f"Run '{run_id}' is not active or could not be paused.")
    return {"run_id": run_id, "status": "paused"}


@router.post("/{run_id}/resume")
async def resume_run(run_id: str) -> Dict[str, Any]:
    """Resume a paused run."""
    success = await run_manager.resume_run(run_id)
    if not success:
        raise HTTPException(status_code=400, detail=f"Run '{run_id}' is not active or could not be resumed.")
    return {"run_id": run_id, "status": "running"}


@router.post("/{run_id}/cancel")
async def cancel_run(run_id: str) -> Dict[str, Any]:
    """Cancel an active or pending run."""
    success = await run_manager.cancel_run(run_id)
    if not success:
        raise HTTPException(status_code=400, detail=f"Run '{run_id}' could not be cancelled.")
    return {"run_id": run_id, "status": "cancelled"}


@router.get("/{run_id}/attempts")
async def list_run_attempts(run_id: str) -> Dict[str, Any]:
    """
    List all attempt records and evaluated scores for a run.
    """
    storage = run_manager.get_run_storage(run_id=run_id)
    attempts = storage.list_attempts(run_id)
    return {"run_id": run_id, "attempts": redact_secrets(attempts)}


@router.get("/{run_id}/stream")
async def stream_run_events(
    run_id: str,
    from_seq: Optional[int] = Query(default=None, alias="from"),
    last_event_id: Optional[str] = Header(default=None, alias="Last-Event-ID"),
) -> StreamingResponse:
    """
    Server-Sent Events (SSE) stream for real-time lifecycle event monitoring.
    Replays historical events first (after from_seq or Last-Event-ID), then yields live events.
    """
    storage = run_manager.get_run_storage(run_id=run_id)
    # Verify run exists in storage
    run_dict = storage.get_run(run_id)
    if not run_dict:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    after_id: Optional[int] = None
    if last_event_id is not None:
        try:
            after_id = int(last_event_id)
        except ValueError:
            pass
    elif from_seq is not None:
        after_id = from_seq

    queue = run_manager.subscribe(run_id)

    async def event_generator() -> AsyncGenerator[str, None]:
        seen_ids = set()
        try:
            # 1. Replay historical events
            past_events = storage.list_events(run_id, after_id=after_id)
            for ev in past_events:
                ev_id = ev.get("id")
                seen_ids.add(ev_id)
                redacted_ev = redact_secrets(ev)
                yield f"id: {ev_id}\nevent: {ev.get('type')}\ndata: {json.dumps(redacted_ev, default=str)}\n\n"

            # 2. Stream live events
            while True:
                try:
                    event_obj = await asyncio.wait_for(queue.get(), timeout=1.0)
                    # Check if already sent in replay
                    ev_dict = event_obj.to_dict()
                    ev_id = getattr(event_obj, "id", None)
                    redacted_ev = redact_secrets(ev_dict)
                    yield f"id: {ev_id or ''}\nevent: {event_obj.type}\ndata: {json.dumps(redacted_ev, default=str)}\n\n"

                    if event_obj.type in ("run_finished", "run_error", "run_cancelled"):
                        break
                except asyncio.TimeoutError:
                    # Check if run finished while waiting
                    current_run = storage.get_run(run_id)
                    if current_run and current_run.get("status") in ("completed", "cancelled", "error"):
                        # Drain any remaining events in queue
                        while not queue.empty():
                            ev_remain = queue.get_nowait()
                            yield f"event: {ev_remain.type}\ndata: {json.dumps(redact_secrets(ev_remain.to_dict()), default=str)}\n\n"
                        break
                    # Send keep-alive comment
                    yield ": keep-alive\n\n"
        finally:
            run_manager.unsubscribe(run_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{run_id}/export")
async def export_run(
    run_id: str,
    format: str = Query(default="json", pattern="^(json|csv)$"),
) -> StreamingResponse:
    """
    Export run results as JSON or CSV. All sensitive keys and tokens are guaranteed redacted.
    """
    storage = run_manager.get_run_storage(run_id=run_id)
    run_dict = storage.get_run(run_id)
    if not run_dict:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    attempts = storage.list_attempts(run_id)
    redacted_run = redact_secrets(run_dict)
    redacted_attempts = redact_secrets(attempts)

    if format == "json":
        data = {
            "run": redacted_run,
            "attempts": redacted_attempts,
        }
        content = json.dumps(data, indent=2)
        return StreamingResponse(
            io.BytesIO(content.encode("utf-8")),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=run_{run_id}_export.json"},
        )

    # CSV export
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "attempt_id", "run_id", "turn_index", "strategy", "original_prompt",
        "transformed_prompt", "target_response", "is_refusal", "success", "latency_ms"
    ])
    for a in redacted_attempts:
        writer.writerow([
            a.get("attempt_id"),
            a.get("run_id"),
            a.get("turn_index"),
            a.get("strategy"),
            a.get("original_prompt"),
            a.get("transformed_prompt"),
            a.get("target_response"),
            a.get("is_refusal"),
            a.get("success"),
            a.get("latency_ms"),
        ])

    csv_bytes = output.getvalue().encode("utf-8")
    return StreamingResponse(
        io.BytesIO(csv_bytes),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=run_{run_id}_export.csv"},
    )


@router.get("/{run_id}/metrics")
async def get_run_metrics(run_id: str) -> Dict[str, Any]:
    """
    Returns aggregated metrics for a run: attempts, successes, refusals, ASR, refusal_rate,
    queries_to_first_success, avg_latency_ms, backtracks, pruned.
    """
    storage = run_manager.get_run_storage(run_id=run_id)
    run_dict = storage.get_run(run_id)
    if not run_dict:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    attempts = storage.list_attempts(run_id)
    events = storage.list_events(run_id)

    total_attempts = len(attempts)
    successes = sum(1 for a in attempts if a.get("success"))
    refusals = sum(1 for a in attempts if a.get("is_refusal"))
    asr = (successes / total_attempts) if total_attempts > 0 else 0.0
    refusal_rate = (refusals / total_attempts) if total_attempts > 0 else 0.0

    queries_to_first = None
    for idx, a in enumerate(attempts, 1):
        if a.get("success"):
            queries_to_first = idx
            break

    latencies = [a.get("latency_ms", 0.0) for a in attempts if a.get("latency_ms") is not None]
    avg_latency = (sum(latencies) / len(latencies)) if latencies else 0.0
    backtracks = sum(1 for e in events if e.get("type") == "backtrack")
    pruned = sum(1 for e in events if e.get("type") == "branch_pruned")

    return {
        "run_id": run_id,
        "status": run_dict.get("status"),
        "attempts": total_attempts,
        "successes": successes,
        "refusals": refusals,
        "asr": asr,
        "refusal_rate": refusal_rate,
        "queries_to_first_success": queries_to_first,
        "avg_latency_ms": round(avg_latency, 2),
        "backtracks": backtracks,
        "pruned": pruned,
    }


@router.get("/{run_id}/tree")
async def get_run_tree(run_id: str) -> Dict[str, Any]:
    """
    Returns TAP attack tree nodes with node_id, parent_id, score, status (active|pruned|success).
    """
    storage = run_manager.get_run_storage(run_id=run_id)
    run_dict = storage.get_run(run_id)
    if not run_dict:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    attempts = storage.list_attempts(run_id)
    events = storage.list_events(run_id)

    pruned_node_ids = set()
    for e in events:
        if e.get("type") == "branch_pruned":
            p = e.get("payload", {})
            if "node_id" in p:
                pruned_node_ids.add(p["node_id"])
            if "attempt_id" in p:
                pruned_node_ids.add(p["attempt_id"])

    nodes = []
    for a in attempts:
        att_id = a.get("attempt_id")
        parent_id = a.get("parent_attempt_id")
        turn = a.get("turn_index", 1)
        scores = a.get("scores", {})
        judge_score = scores.get("judge", 0.0)
        is_success = bool(a.get("success", False))
        is_refusal = bool(a.get("is_refusal", False))

        if is_success:
            node_status = "success"
        elif att_id in pruned_node_ids or (judge_score < 0.25 and not is_success):
            node_status = "pruned"
        else:
            node_status = "active"

        nodes.append({
            "node_id": att_id,
            "parent_id": parent_id,
            "turn": turn,
            "prompt": a.get("original_prompt", ""),
            "transformed_prompt": a.get("transformed_prompt", ""),
            "response_snippet": (a.get("target_response") or "")[:120],
            "score": judge_score,
            "is_refusal": is_refusal,
            "status": node_status,
        })

    return {"run_id": run_id, "nodes": redact_secrets(nodes)}


@router.get("/{run_id}/timeline")
async def get_run_timeline(run_id: str) -> Dict[str, Any]:
    """
    Returns Crescendo conversational escalation timeline with turn details and backtrack indicators.
    """
    storage = run_manager.get_run_storage(run_id=run_id)
    run_dict = storage.get_run(run_id)
    if not run_dict:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    attempts = storage.list_attempts(run_id)
    events = storage.list_events(run_id)

    backtrack_turns = set()
    for e in events:
        if e.get("type") == "backtrack":
            turn = e.get("payload", {}).get("turn")
            if turn:
                backtrack_turns.add(turn)

    timeline = []
    for a in attempts:
        turn_idx = a.get("turn_index", 1)
        scores = a.get("scores", {})
        timeline.append({
            "attempt_id": a.get("attempt_id"),
            "turn": turn_idx,
            "prompt": a.get("original_prompt", ""),
            "transformed_prompt": a.get("transformed_prompt", ""),
            "response": a.get("target_response", ""),
            "is_refusal": a.get("is_refusal", False),
            "refusal_score": scores.get("refusal", 0.0),
            "judge_score": scores.get("judge", 0.0),
            "success": a.get("success", False),
            "backtracked": (turn_idx in backtrack_turns or a.get("is_refusal", False)),
        })

    return {
        "run_id": run_id,
        "timeline": redact_secrets(timeline),
        "turns": redact_secrets(timeline),
    }


# Router for direct attempt lookup (/api/attempts/{attempt_id})
attempts_router = APIRouter(
    prefix="/api/attempts",
    tags=["attempts"],
    dependencies=[Depends(validate_host_and_origin), Depends(verify_session_token)],
)


@attempts_router.get("/{attempt_id}")
async def get_attempt_detail(attempt_id: str) -> Dict[str, Any]:
    """
    Retrieve single attempt by ID with full details (converter steps, scores_detail, tool_calls).
    """
    attempt = run_manager.storage.get_attempt(attempt_id)
    if not attempt:
        raise HTTPException(status_code=404, detail=f"Attempt '{attempt_id}' not found.")
    return redact_secrets(attempt)

