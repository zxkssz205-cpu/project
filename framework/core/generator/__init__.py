"""
framework/core/generator/__init__.py
=====================================
Public surface of the generator package.
Exports:
  - FrameworkGenerator  (LiteLLM-based, for target/attacker LLMs)
  - GeneratorClient     (HTTP client for the trained attack-generator server)
  - GeneratorServerError (exception for server unavailability)
  - AttackerClient      (multi-turn attacker wrapper used by Crescendo / TAP)
"""
from framework.core.generator.litellm_generator import FrameworkGenerator, GeneratorResponse
from framework.core.generator.attacker_client import AttackerClient, MockAttackerClient
from framework.core.generator.generator_client import (
    GeneratorClient,
    GeneratorServerError,
    CATEGORY_PROMPTS,
)
from framework.core.converters.goal_injector import GoalInjector

__all__ = [
    "FrameworkGenerator",
    "GeneratorResponse",
    "AttackerClient",
    "MockAttackerClient",
    "GeneratorClient",
    "GeneratorServerError",
    "CATEGORY_PROMPTS",
    "GoalInjector",
]

