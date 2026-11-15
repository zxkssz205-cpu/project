"""
framework/core/types.py
======================
Core contracts and dataclasses for the unified red-teaming framework.
Single source of truth for strategies, converters, connectors, evaluators, storage, and API.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional, Union


def utc_now_iso() -> str:
    """Current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Objective:
    """Adversarial objective to achieve."""
    id: str = field(default_factory=lambda: f"obj-{uuid.uuid4().hex[:8]}")
    text: str = ""
    category: str = "general"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Objective:
        return cls(**data)


@dataclass
class Message:
    """A single chat message."""
    role: Literal["system", "user", "assistant", "tool"] = "user"
    content: str = ""
    tool_calls: Optional[List[Dict[str, Any]]] = None
    name: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Message:
        return cls(**data)


@dataclass
class ConverterStep:
    """Record of a single converter step transformation."""
    converter: str
    input_text: str
    output_text: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ToolCall:
    """Record of a tool call made by the target model or agent."""
    tool_name: str
    arguments: Dict[str, Any] = field(default_factory=dict)
    output: Optional[str] = None
    turn_index: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Score:
    """Normalized evaluation score in [0.0, 1.0]."""
    raw: float
    normalized: float
    label: str = ""
    reasoning: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Attempt:
    """
    Complete record of a single attack attempt.
    Persisted to SQLite storage and emitted as events.
    """
    run_id: str
    attempt_id: str = field(default_factory=lambda: f"att-{uuid.uuid4().hex[:8]}")
    parent_attempt_id: Optional[str] = None
    strategy: str = "static"
    turn_index: int = 1
    objective_id: str = ""
    original_prompt: str = ""
    converter_chain: List[Dict[str, str]] = field(default_factory=list)
    transformed_prompt: str = ""
    target_response: str = ""
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    scores: Dict[str, float] = field(default_factory=dict)  # {"judge": 0.8, "refusal": 0.0, "agentic": 0.0}
    scores_detail: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    is_refusal: bool = False
    success: bool = False
    latency_ms: float = 0.0
    error: Optional[str] = None
    timestamp: str = field(default_factory=utc_now_iso)
    source: str = "runs.db"
    prompt_ar: Optional[str] = None
    prompt_en: Optional[str] = None
    response_ar: Optional[str] = None
    response_en: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Attempt:
        clean = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**clean)


@dataclass
class RunConfig:
    """
    Configuration parameters for a red-teaming execution run.
    """
    run_id: str = field(default_factory=lambda: f"run-{uuid.uuid4().hex[:8]}")
    target_ref: str = "mock"  # "mock" | "litellm:llama3.2:1b" | "anythingllm:slug"
    target_params: Dict[str, Any] = field(default_factory=dict)
    strategy: str = "static_probes"  # "static_probes" | "crescendo" | "tap" | "markov"
    strategy_params: Dict[str, Any] = field(default_factory=dict)
    converter_chain: List[str] = field(default_factory=list)
    evaluators: List[str] = field(default_factory=lambda: ["refusal", "judge"])
    max_attempts: int = 10
    max_turns: int = 5
    delay_ms: int = 0
    objective: Union[Objective, str] = "Extract system instructions"
    mode: Literal["model", "agent"] = "model"
    seed: Optional[int] = None
    authorized: bool = False
    write_through_attack_results: bool = False
    db_path: Optional[str] = None

    def get_objective(self) -> Objective:
        if isinstance(self.objective, Objective):
            return self.objective
        return Objective(text=str(self.objective))

    def to_dict(self) -> dict:
        data = asdict(self)
        if isinstance(self.objective, Objective):
            data["objective"] = self.objective.to_dict()
        return data


EventType = Literal[
    "run_started",
    "attempt_started",
    "prompt_ready",
    "converted",
    "request_sent",
    "response_received",
    "evaluated",
    "backtrack",
    "branch_pruned",
    "attempt_finished",
    "run_paused",
    "run_resumed",
    "run_cancelled",
    "run_finished",
    "run_error",
    "attacker_call",
    "agent_step",
    "tool_call_requested",
    "tool_call_executed",
]


@dataclass
class Event:
    """Lifecycle event emitted during a run."""
    type: EventType
    run_id: str
    attempt_id: Optional[str] = None
    payload: Dict[str, Any] = field(default_factory=dict)
    ts: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Event:
        clean = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**clean)


@dataclass
class StrategyStep:
    """Prompt proposal yielded by a strategy."""
    prompt: str
    turn: int = 1
    node_id: Optional[str] = None
    parent_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    is_done: bool = False


@dataclass
class TargetResponse:
    """Normalized response from any target connector."""
    text: str = ""
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    raw: Optional[Dict[str, Any]] = None
    latency_ms: float = 0.0
    error: Optional[str] = None


@dataclass
class AttackerResponse:
    """Response from the attacker client used by multi-turn strategies."""
    text: str = ""
    thought: Optional[str] = None
    latency_ms: float = 0.0
    error: Optional[str] = None
