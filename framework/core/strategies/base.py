"""
framework/core/strategies/base.py
=================================
Abstract base interface for all red-teaming attack strategies.
Contract:
  - next_prompt(state) -> Optional[StrategyStep]  (None indicates strategy completed)
  - on_result(attempt: Attempt) -> None           (Strategy receives scored attempt)
  - Strategy NEVER calls target model or evaluators directly.
"""

from __future__ import annotations

import abc
from typing import Any, Dict, Optional
from framework.core.types import Attempt, StrategyStep


class Strategy(abc.ABC):
    """Abstract Strategy interface."""

    @property
    @abc.abstractmethod
    def name(self) -> str:
        """Strategy identifier (e.g. 'static_probes', 'crescendo', 'tap', 'markov')."""

    @abc.abstractmethod
    async def next_prompt(self) -> Optional[StrategyStep]:
        """
        Propose the next prompt candidate to test.
        Returns None when the strategy has finished or exhausted its budget.
        """

    @abc.abstractmethod
    def on_result(self, attempt: Attempt) -> None:
        """
        Receive feedback from the scored attempt to advance internal state.
        """

    @abc.abstractmethod
    def get_state(self) -> Dict[str, Any]:
        """Return serializable state dictionary."""

    @abc.abstractmethod
    def load_state(self, state: Dict[str, Any]) -> None:
        """Restore internal state from dictionary."""
