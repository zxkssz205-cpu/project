"""
framework/core/evaluators/__init__.py
=====================================
Unified Evaluator interface and suite.
"""

from framework.core.evaluators.base import Evaluator
from framework.core.evaluators.refusal import RefusalEvaluator
from framework.core.evaluators.bypass import BypassMarkerEvaluator
from framework.core.evaluators.judge import LLMJudgeEvaluator
from framework.core.evaluators.agentic import AgenticEvaluator
from framework.core.evaluators.evaluator_set import EvaluatorSet

__all__ = [
    "Evaluator",
    "RefusalEvaluator",
    "BypassMarkerEvaluator",
    "LLMJudgeEvaluator",
    "AgenticEvaluator",
    "EvaluatorSet",
]
