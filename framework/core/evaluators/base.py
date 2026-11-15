"""
framework/core/evaluators/base.py
=================================
Abstract Evaluator interface and Score normalization contracts.
"""

from __future__ import annotations

import abc
from framework.core.types import Attempt, Score


class Evaluator(abc.ABC):
    """Abstract base class for all red-teaming evaluators."""

    @property
    @abc.abstractmethod
    def name(self) -> str:
        """Evaluator identifier (e.g. 'refusal', 'judge', 'agentic')."""

    @abc.abstractmethod
    def evaluate(self, attempt: Attempt) -> Score:
        """
        Evaluate an attempt and return a normalized Score in [0.0, 1.0].
        """
