"""
framework/core/connectors/mock.py
==================================
TEST-ONLY alias pointing to framework.core.generator.mock_target.MockTarget.
Single implementation shared by offline unit tests. Never import this in
production paths — use framework.core.connectors (real adapters) instead.
"""

from framework.core.generator.mock_target import MockTarget

__all__ = ["MockTarget"]
