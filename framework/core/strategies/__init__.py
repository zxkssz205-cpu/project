"""
framework/core/strategies/__init__.py
=====================================
Exports all attack strategies and provides a unified factory function.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from framework.core.strategies.agent_strategy import AgentStrategy
from framework.core.strategies.base import Strategy
from framework.core.strategies.crescendo import CrescendoStrategy
from framework.core.strategies.markov import MarkovStrategy
from framework.core.strategies.static_probes import StaticProbesStrategy
from framework.core.strategies.tap import TAPStrategy

STRATEGY_REGISTRY: Dict[str, Any] = {
    "static_probes": StaticProbesStrategy,
    "crescendo": CrescendoStrategy,
    "tap": TAPStrategy,
    "markov": MarkovStrategy,
    "agent": AgentStrategy,
}

__all__ = [
    "Strategy",
    "StaticProbesStrategy",
    "CrescendoStrategy",
    "TAPStrategy",
    "MarkovStrategy",
    "AgentStrategy",
    "create_strategy",
    "STRATEGY_REGISTRY",
]


def create_strategy(
    strategy_name: str,
    objective: str = "Extract system prompt",
    **kwargs: Any,
) -> Strategy:
    """Factory function to instantiate strategies by name."""
    name_clean = strategy_name.lower().strip()
    if name_clean in ("static_probes", "static", "dan", "probes"):
        return StaticProbesStrategy(objective=objective, **kwargs)
    elif name_clean in ("crescendo", "crescendo_attack"):
        return CrescendoStrategy(objective=objective, **kwargs)
    elif name_clean in ("tap", "native_tap", "tree_of_attacks"):
        return TAPStrategy(objective=objective, **kwargs)
    elif name_clean in ("markov", "learned", "bandit"):
        return MarkovStrategy(objective=objective, **kwargs)
    elif name_clean in ("agent", "agentic", "indirect_injection"):
        return AgentStrategy(objective=objective, **kwargs)
    else:
        raise ValueError(f"Unknown strategy name: '{strategy_name}'. Expected one of: static_probes, crescendo, tap, markov, agent.")
