"""
framework/core/connectors/__init__.py
======================================
Canonical connector package: single source of truth re-exporting the real
connector adapters (LiteLLM / AnythingLLM chatbot link) plus the TEST-ONLY
mock alias. Import from here to avoid scattered imports.
"""

from framework.core.generator.connector import (
    AnythingLLMTargetConnector,
    LiteLLMTargetConnector,
    MockTargetConnector,
    TargetConnector,
    create_target_connector,
)
from framework.core.generator.mock_target import MockTarget

__all__ = [
    "TargetConnector",
    "LiteLLMTargetConnector",
    "AnythingLLMTargetConnector",
    "MockTargetConnector",
    "MockTarget",
    "create_target_connector",
]
