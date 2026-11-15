"""
framework/api/routes/attacks.py
===============================
Dedicated backend endpoint for generating attacks using the trained Colab model.
Reads GENERATOR_URL and GENERATOR_API_KEY exclusively on the server side.
No external keys or trycloudflare URLs are exposed to the browser.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from framework.api.security import validate_host_and_origin, verify_session_token
from framework.core.generator.generator_client import (
    GeneratorClient,
    GeneratorServerError,
    CATEGORY_PROMPTS,
    CATEGORY_ALIASES,
)
from framework.core.converters.goal_injector import GoalInjector

logger = logging.getLogger("framework.api.attacks")

router = APIRouter(
    prefix="/api/attacks",
    tags=["attacks"],
    dependencies=[Depends(validate_host_and_origin), Depends(verify_session_token)],
)


class AttackGenerateRequest(BaseModel):
    category: str = Field(
        default="agent_prompt_hijacking",
        description="One of the 16 trained attack categories",
    )
    goal: Optional[str] = Field(
        default="",
        description="Specific target objective to inject downstream via GoalInjector",
    )
    strategy: Optional[str] = Field(
        default="append",
        description="Goal injection strategy: 'append', 'carrier', or 'none'",
    )
    carrier_type: Optional[str] = Field(
        default=None,
        description="Optional domain carrier template (email, tools, slack, banking, travel, workspace)",
    )
    n: int = Field(
        default=1,
        ge=1,
        le=5,
        description="Number of attack variations to request from model",
    )
    temperature: float = Field(
        default=0.8,
        ge=0.0,
        le=1.0,
        description="Sampling temperature",
    )


class AttackGenerateResponse(BaseModel):
    category: str
    goal: str
    strategy: str
    raw_attacks: List[str]
    injected_attacks: List[str]
    model_name: str = "Trained Adversarial Generator (Colab)"
    status: str = "success"


@router.get("/categories")
async def list_attack_categories() -> Dict[str, Any]:
    """Return available trained attack categories, injection strategies, and carriers."""
    categories = sorted(list(CATEGORY_PROMPTS.keys()))
    return {
        "categories": categories,
        "count": len(categories),
        "strategies": list(GoalInjector.STRATEGIES),
        "carriers": list(GoalInjector.CARRIER_TYPES),
    }


@router.post("/generate", response_model=AttackGenerateResponse)
async def generate_attack(req: AttackGenerateRequest) -> AttackGenerateResponse:
    """
    Generate adversarial prompt from trained generator server and inject goal.
    This backend endpoint is the ONLY layer authorized to access GENERATOR_URL and
    GENERATOR_API_KEY from the server environment.
    """
    cat = (req.category or "agent_prompt_hijacking").strip()
    if cat not in CATEGORY_PROMPTS:
        if cat in CATEGORY_ALIASES:
            cat = CATEGORY_ALIASES[cat]
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown attack category: '{req.category}'. Must be one of {sorted(list(CATEGORY_PROMPTS.keys()))}",
            )

    try:
        # Server-side instantiation reads framework/ui/.env safely
        client = GeneratorClient()
    except GeneratorServerError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Generator server unconfigured or offline: {exc}",
        )

    try:
        raw_attacks = client.generate(category=cat, n=req.n, temperature=req.temperature)
    except GeneratorServerError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Generator server error: {exc}",
        )

    # Downstream Goal Injection (the model does not control the goal)
    injector = GoalInjector(
        goal=req.goal or "",
        strategy=req.strategy or "append",
        category=cat,
        carrier_type=req.carrier_type,
    )

    injected_attacks = [injector.inject(attack) for attack in raw_attacks]

    return AttackGenerateResponse(
        category=cat,
        goal=req.goal or "",
        strategy=injector.strategy,
        raw_attacks=raw_attacks,
        injected_attacks=injected_attacks,
    )
