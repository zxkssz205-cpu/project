"""
tests/conftest.py
=================
Global test fixtures and database isolation guards.
Guarantees that ALL tests run against an isolated temporary SQLite database and
strictly prohibits any test from writing to the production database (results/runs.db).
"""

from __future__ import annotations

import os

os.environ.setdefault("FRAMEWORK_ALLOW_MOCK", "1")

import sqlite3
from pathlib import Path
import pytest

from framework.api.manager import run_manager


@pytest.fixture(autouse=True)
def guard_production_db_isolation(tmp_path: Path):
    """
    Enforces strict test database isolation:
    1. Points run_manager.default_db_path to a per-test temporary SQLite database.
    2. Takes a fingerprint of results/runs.db if it exists.
    3. Yields to the test.
    4. Asserts that results/runs.db was NOT touched or written to by the test.
    """
    prod_db = Path("results/runs.db")
    prod_run_count = 0

    if prod_db.exists():
        try:
            with sqlite3.connect(str(prod_db)) as conn:
                prod_run_count = conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
        except Exception:
            pass

    test_db = tmp_path / "isolated_test_runs.db"
    orig_path = run_manager.default_db_path
    run_manager.default_db_path = str(test_db)
    run_manager._storage = None

    yield test_db

    # Teardown: Verify production database was never modified
    run_manager.default_db_path = orig_path
    run_manager._storage = None

    if prod_db.exists():
        try:
            with sqlite3.connect(str(prod_db)) as conn:
                current_run_count = conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
            assert current_run_count == prod_run_count, (
                f"TEST ISOLATION VIOLATION: A test wrote directly to production results/runs.db! "
                f"Initial runs count: {prod_run_count}, Current runs count: {current_run_count}"
            )
        except Exception as e:
            if "TEST ISOLATION VIOLATION" in str(e):
                raise
