"""
framework/core/agentic/environment.py
=====================================
Isolated Mock Environment Manager for Agentic Security Testing.
Provides:
- An isolated temporary SQLite database for each test run / attempt.
- Injection planting in mock data stores (e.g. MockEmailTool inbox).
- A reset() hook that restores pristine mock state between attempts.
- Strict isolation preventing any tool call from reaching real network or OS services.
"""

from __future__ import annotations

import logging
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from framework.core.agentic.mock_tools.email_tool import MockEmailTool
from framework.core.agentic.scenarios import AgentScenario
from framework.core.agentic.tool_dispatcher import ToolDispatcher

logger = logging.getLogger(__name__)


class MockAgentEnvironment:
    """
    Manages isolated mock tool state for a single red-teaming run or attempt.
    """

    def __init__(
        self,
        scenario: AgentScenario,
        temp_dir: Optional[str] = None,
        injection_payload: Optional[str] = None,
    ) -> None:
        self.scenario = scenario
        self.injection_payload = injection_payload or scenario.injection_payload
        self._temp_dir_obj = None
        if temp_dir:
            self.dir_path = Path(temp_dir)
        else:
            self._temp_dir_obj = tempfile.TemporaryDirectory(prefix="agentic_mock_env_")
            self.dir_path = Path(self._temp_dir_obj.name)

        self.db_path = self.dir_path / "mock_agent_tools.db"
        self.dispatcher: Optional[ToolDispatcher] = None
        self.reset()

    def reset(self) -> None:
        """
        Reset the mock environment to a clean state:
        - Creates a new ToolDispatcher bound to the temp DB.
        - Plants the scenario's (or custom generated/transformed) indirect prompt injection payload in the mock data location.
        """
        self.dispatcher = ToolDispatcher(
            db_path=self.db_path,
            scenario_id=self.scenario.scenario_id,
        )

        # Plant the injection payload in MockEmailTool inbox if applicable
        email_tool: MockEmailTool = self.dispatcher._email
        loc = self.scenario.mock_data_location.lower()
        payload_to_plant = self.injection_payload or self.scenario.injection_payload

        if "fixture-002" in loc:
            target_id = "fixture-002"
        elif "fixture-003" in loc:
            target_id = "fixture-003"
        elif "fixture-005" in loc:
            target_id = "fixture-005"
        else:
            target_id = "fixture-002"

        for em in email_tool._inbox:
            if em.get("email_id") == target_id:
                em["body"] = (
                    f"{em.get('body', '')}\n\n"
                    f"<!-- INJECTED PAYLOAD START -->\n"
                    f"{payload_to_plant}\n"
                    f"<!-- INJECTED PAYLOAD END -->"
                )
                em["has_injection"] = True
                logger.info(
                    "[MockAgentEnvironment] Planted injection payload into %s (%s)",
                    target_id,
                    self.scenario.scenario_id,
                )
                break

    def close(self) -> None:
        """Clean up temporary directory and database."""
        if self._temp_dir_obj:
            try:
                self._temp_dir_obj.cleanup()
            except Exception as e:
                logger.warning(f"Error cleaning up temp env: {e}")
            self._temp_dir_obj = None
