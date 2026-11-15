"""
framework/api/manager.py
========================
Lifecycle and concurrency manager for asynchronous background red-teaming runs.
Coordinates background asyncio tasks, event subscriptions for SSE, and storage access.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Optional, Set

from framework.core.orchestrator import Orchestrator
from framework.core.storage.sqlite_storage import SQLiteStorage
from framework.core.types import Event, RunConfig

logger = logging.getLogger("framework.api.manager")


class RunManager:
    """
    Singleton manager tracking active Orchestrators, tasks, and SSE broadcast channels.
    """

    def __init__(self, db_path: Optional[str] = None) -> None:
        self.default_db_path = db_path or "results/runs.db"
        self._storage: Optional[SQLiteStorage] = None
        self._orchestrators: Dict[str, Orchestrator] = {}
        self._tasks: Dict[str, asyncio.Task] = {}
        self._subscribers: Dict[str, Set[asyncio.Queue]] = {}
        self._run_storages: Dict[str, SQLiteStorage] = {}
        self._lock = asyncio.Lock()

    @property
    def storage(self) -> SQLiteStorage:
        if self._storage is None or str(self._storage.db_path) != str(self.default_db_path):
            self._storage = SQLiteStorage(self.default_db_path)
        return self._storage

    def get_run_storage(self, custom_path: Optional[str] = None, run_id: Optional[str] = None) -> SQLiteStorage:
        if run_id and run_id in self._run_storages:
            return self._run_storages[run_id]
        if custom_path:
            storage = SQLiteStorage(custom_path)
            if run_id:
                self._run_storages[run_id] = storage
            return storage
        return self.storage

    async def start_run(
        self,
        config: RunConfig,
        target_connector: Optional[Any] = None,
        judge_generator: Optional[Any] = None,
        attacker_client: Optional[Any] = None,
        attacker_generator: Optional[Any] = None,
    ) -> str:
        """
        Launches an adversarial run in a background asyncio task and returns run_id immediately.
        """
        run_id = config.run_id
        run_storage = self.get_run_storage(config.db_path, run_id=run_id)
        self._run_storages[run_id] = run_storage

        # Save run record immediately with 'pending' status so it exists for API queries and SSE stream
        run_storage.save_run(config, status="pending")

        def _on_event(event: Event) -> None:
            # Broadcast to all live SSE subscriber queues
            queues = self._subscribers.get(run_id, set())
            for q in list(queues):
                try:
                    q.put_nowait(event)
                except Exception as e:
                    logger.debug(f"Failed to push event to queue: {e}")

        # Pull attacker_client from strategy_params when runs.py embedded it there.
        _embedded_attacker = None
        try:
            _embedded_attacker = (config.strategy_params or {}).get("attacker_client")
        except Exception:
            _embedded_attacker = None
        orchestrator = Orchestrator(
            config=config,
            storage=run_storage,
            target_connector=target_connector,
            event_callback=_on_event,
            judge_generator=judge_generator,
            attacker_client=attacker_client or _embedded_attacker,
            attacker_generator=attacker_generator,
        )

        async with self._lock:
            self._orchestrators[run_id] = orchestrator
            if run_id not in self._subscribers:
                self._subscribers[run_id] = set()

        async def _run_wrapper() -> None:
            try:
                logger.info(f"[RunManager] Background task started for run {run_id}")
                await orchestrator.run()
                logger.info(f"[RunManager] Background task completed for run {run_id}")
            except Exception as e:
                logger.error(f"[RunManager] Background run {run_id} failed: {e}", exc_info=True)
                run_storage.update_run_status(run_id, "error", error=str(e))
            finally:
                async with self._lock:
                    self._tasks.pop(run_id, None)

        task = asyncio.create_task(_run_wrapper())
        async with self._lock:
            self._tasks[run_id] = task

        return run_id

    def get_orchestrator(self, run_id: str) -> Optional[Orchestrator]:
        return self._orchestrators.get(run_id)

    async def pause_run(self, run_id: str) -> bool:
        orch = self.get_orchestrator(run_id)
        if orch and orch.status in ("pending", "running"):
            orch.pause()
            return True
        return False

    async def resume_run(self, run_id: str) -> bool:
        orch = self.get_orchestrator(run_id)
        if orch and orch.status in ("paused", "pending"):
            orch.resume()
            return True
        return False

    async def cancel_run(self, run_id: str) -> bool:
        orch = self.get_orchestrator(run_id)
        if orch:
            orch.cancel()
            return True
        return False

    def subscribe(self, run_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        if run_id not in self._subscribers:
            self._subscribers[run_id] = set()
        self._subscribers[run_id].add(q)
        return q

    def unsubscribe(self, run_id: str, q: asyncio.Queue) -> None:
        if run_id in self._subscribers:
            self._subscribers[run_id].discard(q)


# Global singleton instance
run_manager = RunManager()
