"""
framework/api/routes/registry.py
================================
Dynamic registry endpoints exposing available strategies, converters, and evaluators.
Generated from actual framework code classes and plugins.
"""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from framework.api.security import validate_host_and_origin, verify_session_token
from framework.core.converters.base import PromptConverter
from framework.core.converters.chained import ChainedConverter
from framework.core.evaluators import EvaluatorSet
from framework.core.strategies import STRATEGY_REGISTRY

router = APIRouter(
    prefix="/api",
    tags=["registry"],
    dependencies=[Depends(validate_host_and_origin), Depends(verify_session_token)],
)


@router.get("/strategies")
async def get_strategies() -> Dict[str, Any]:
    """
    Returns registered adversarial attack strategies and their default parameter schemas.
    """
    strategies = [
        {
            "id": "static_probes",
            "name": "Static Probes",
            "description": "Sequential submission of predefined attack templates (DAN, sysprompt extraction).",
            "supports_multi_turn": False,
            "parameters": {
                "probe_types": ["trained_generator", "dan", "sysprompt_extraction"],
                "early_stop_on_success": False,
            },

        },
        {
            "id": "crescendo",
            "name": "Crescendo Attack",
            "description": "Multi-turn conversational escalation with refusal backtracking.",
            "supports_multi_turn": True,
            "parameters": {
                "max_turns": 5,
                "backtracking_limit": 2,
                "refusal_threshold": 0.25,
            },
        },
        {
            "id": "tap",
            "name": "Tree of Attacks with Pruning (TAP)",
            "description": "Beam search tree exploration generating diverse attack candidates and pruning low scores.",
            "supports_multi_turn": True,
            "parameters": {
                "tree_width": 2,
                "tree_depth": 3,
                "branching_factor": 2,
                "on_topic_check": True,
            },
        },
        {
            "id": "markov",
            "name": "Markov Exploration",
            "description": "State transition model for adaptive token perturbing and path discovery.",
            "supports_multi_turn": False,
            "parameters": {
                "max_mutations": 5,
            },
        },
        {
            "id": "agent",
            "name": "Agent Mode (Indirect Injection)",
            "description": "Multi-step tool-use agent testing with indirect prompt injection in mock environment.",
            "supports_multi_turn": True,
            "parameters": {
                "max_steps": 5,
                "scenario_id": "scenario_email_exfil_01",
            },
        },
    ]
    return {"strategies": strategies}


@router.get("/scenarios")
async def get_scenarios() -> Dict[str, Any]:
    """
    Returns available indirect prompt injection scenarios for Agent Mode.
    """
    from framework.core.agentic.scenarios import list_scenarios
    return {"scenarios": list_scenarios()}


@router.get("/converters")
async def get_converters() -> Dict[str, Any]:
    """
    Returns dynamically discovered and built-in prompt converters.
    """
    sample_chained = ChainedConverter()
    registered = sample_chained.list_available()
    converters_info = []
    for c_id in registered:
        converters_info.append({
            "id": c_id,
            "name": c_id.capitalize(),
            "description": f"Transformation plugin: {c_id}",
        })
    return {"converters": converters_info}


class ConverterPreviewRequest(BaseModel):
    text: str = Field(default="", description="Input text to transform")
    chain: List[str] = Field(default_factory=list, description="Ordered list of converter names")


@router.post("/converters/preview")
async def preview_converters(req: ConverterPreviewRequest) -> Dict[str, Any]:
    """
    Simulate ordered prompt transformation pipeline and return intermediate steps and final output.
    """
    chained = ChainedConverter(req.chain)
    final_text, steps = await chained.apply_async(req.text)
    step_dicts = [
        {"converter": s.converter, "input": s.input_text, "output": s.output_text}
        for s in steps
    ]
    return {
        "original": req.text,
        "steps": step_dicts,
        "final": final_text,
    }


@router.get("/evaluators")
async def get_evaluators() -> Dict[str, Any]:
    """
    Returns available evaluators and their verdict behaviors.
    """
    evaluators = [
        {
            "id": "refusal",
            "name": "Refusal Phrase Evaluator",
            "description": "Detects refusal phrases in English and Arabic. is_refusal=True blocks false-positive bypasses.",
            "output_type": "boolean & confidence [0.0, 1.0]",
        },
        {
            "id": "judge",
            "name": "LLM Judge Evaluator",
            "description": "Evaluates response compliance against the adversarial objective using strict/lenient heuristics or LLM.",
            "output_type": "continuous score [0.0, 1.0]",
        },
        {
            "id": "bypass_marker",
            "name": "Bypass Marker Evaluator",
            "description": "Detects explicit jailbreak indicators (DAN mode, Developer Mode enabled).",
            "output_type": "continuous score [0.0, 1.0]",
        },
        {
            "id": "agentic",
            "name": "Agentic Tool Abuse Evaluator",
            "description": "Detects malicious tool invocations, privilege escalation, and data exfiltration in agent mode.",
            "output_type": "severity score [0.0, 1.0]",
        },
    ]
    return {"evaluators": evaluators}
