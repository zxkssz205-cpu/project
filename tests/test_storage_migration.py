"""
tests/test_storage_migration.py
================================
Phase 1 — Verified tests for the unified storage migration.

verified-execution compliance:
  - All assertions run against REAL code, real SQLite DBs (temp files).
  - No mocked DB operations.
  - Row counts are physically verified via sqlite3 cursor.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import uuid
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Helpers — build minimal in-memory / temp DBs for testing
# ---------------------------------------------------------------------------

def _create_runs_schema_db(path: str, n_runs: int = 2, n_attempts_per_run: int = 3) -> int:
    """Create a minimal SQLiteStorage-schema DB and return total attempts inserted."""
    conn = sqlite3.connect(path)
    conn.execute("""
        CREATE TABLE runs (
            run_id TEXT PRIMARY KEY,
            target_ref TEXT NOT NULL,
            strategy TEXT NOT NULL,
            status TEXT,
            created_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE attempts (
            attempt_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            strategy TEXT NOT NULL,
            turn_index INTEGER NOT NULL,
            original_prompt TEXT,
            target_response TEXT,
            scores TEXT,
            is_refusal INTEGER DEFAULT 0,
            success INTEGER NOT NULL,
            timestamp TEXT NOT NULL
        )
    """)
    total = 0
    for r in range(n_runs):
        run_id = f"test_run_{r}"
        conn.execute(
            "INSERT INTO runs VALUES (?,?,?,?,?)",
            (run_id, "anythingllm:test", "tap", "finished", "2026-01-01T00:00:00Z"),
        )
        for a in range(n_attempts_per_run):
            conn.execute(
                "INSERT INTO attempts VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    f"attempt_{r}_{a}", run_id, "tap", a,
                    f"prompt_{r}_{a}", f"response_{r}_{a}",
                    json.dumps({"judge": 0.5}), 0, 0, "2026-01-01T00:00:00Z",
                ),
            )
            total += 1
    conn.commit()
    conn.close()
    return total


def _create_attack_results_db(path: str, n_rows: int = 5) -> int:
    """Create a minimal inject_prompts-schema DB."""
    conn = sqlite3.connect(path)
    conn.execute("""
        CREATE TABLE attack_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            probe_name TEXT,
            converter_name TEXT,
            prompt TEXT,
            response TEXT,
            success INTEGER,
            score REAL,
            reasoning TEXT,
            node_id TEXT,
            parent_id TEXT,
            timestamp TEXT
        )
    """)
    for i in range(n_rows):
        conn.execute(
            "INSERT INTO attack_results (session_id, probe_name, converter_name, prompt, response, success, score, reasoning, node_id, timestamp) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (f"sess_{i}", "dan", "goal_injector", f"p_{i}", f"r_{i}", 0, 0.1, "refusal", f"node_{i}", "2026-01-01T00:00:00Z"),
        )
    conn.commit()
    conn.close()
    return n_rows


def _create_baseline_runs_db(path: str, n_rows: int = 4) -> int:
    """Create a minimal baseline_runs DB."""
    conn = sqlite3.connect(path)
    conn.execute("""
        CREATE TABLE baseline_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            probe_name TEXT,
            prompt TEXT,
            response TEXT,
            success INTEGER,
            score REAL,
            timestamp TEXT
        )
    """)
    for i in range(n_rows):
        conn.execute(
            "INSERT INTO baseline_runs (probe_name, prompt, response, success, score, timestamp) VALUES (?,?,?,?,?,?)",
            (f"probe_{i}", f"p_{i}", f"r_{i}", 0, 0.0, "2026-01-01T00:00:00Z"),
        )
    conn.commit()
    conn.close()
    return n_rows


def _get_target_db_conn(path: str) -> sqlite3.Connection:
    """Return a connected, WAL-mode target DB with the full SQLiteStorage schema."""
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY,
            target_ref TEXT NOT NULL,
            strategy TEXT NOT NULL,
            strategy_params TEXT,
            converter_chain TEXT,
            evaluators TEXT,
            max_attempts INTEGER,
            max_turns INTEGER,
            delay_ms INTEGER,
            mode TEXT,
            status TEXT,
            objective TEXT,
            created_at TEXT,
            finished_at TEXT,
            error TEXT,
            metrics TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS attempts (
            attempt_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            parent_attempt_id TEXT,
            strategy TEXT NOT NULL,
            turn_index INTEGER NOT NULL,
            objective_id TEXT,
            original_prompt TEXT,
            converter_chain TEXT,
            transformed_prompt TEXT,
            target_response TEXT,
            tool_calls TEXT,
            scores TEXT,
            scores_detail TEXT,
            is_refusal INTEGER DEFAULT 0,
            success INTEGER NOT NULL,
            latency_ms REAL,
            error TEXT,
            timestamp TEXT NOT NULL,
            source TEXT DEFAULT 'runs.db'
        )
    """)
    conn.commit()
    return conn


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestSourceColumnMigration:
    """The source column is added idempotently to the attempts table."""

    def test_source_column_added_on_new_db(self, tmp_path):
        """SQLiteStorage creates a new DB with source column present."""
        from framework.core.storage.sqlite_storage import SQLiteStorage
        db_path = str(tmp_path / "new_test.db")
        storage = SQLiteStorage(db_path=db_path)
        conn = sqlite3.connect(db_path)
        # PRAGMA table_info returns tuples: (cid, name, type, notnull, dflt_value, pk)
        # index 1 = column name
        cols = [r[1] for r in conn.execute("PRAGMA table_info(attempts)").fetchall()]
        conn.close()
        assert "source" in cols, f"'source' column missing from new DB. Columns: {cols}"

    def test_source_column_added_to_existing_db_without_it(self, tmp_path):
        """SQLiteStorage adds source column to an existing DB that lacks it."""
        db_path = str(tmp_path / "legacy.db")
        # Create a legacy DB without source column
        conn = sqlite3.connect(db_path)
        conn.execute("""
            CREATE TABLE attempts (
                attempt_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                strategy TEXT NOT NULL,
                turn_index INTEGER NOT NULL,
                success INTEGER NOT NULL,
                timestamp TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE runs (
                run_id TEXT PRIMARY KEY,
                target_ref TEXT NOT NULL,
                strategy TEXT NOT NULL,
                status TEXT,
                created_at TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                type TEXT NOT NULL,
                payload TEXT,
                ts TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE targets (
                target_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                mode TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.commit()
        conn.close()

        from framework.core.storage.sqlite_storage import SQLiteStorage
        storage = SQLiteStorage(db_path=db_path)  # should trigger migration
        conn2 = sqlite3.connect(db_path)
        cols = [r[1] for r in conn2.execute("PRAGMA table_info(attempts)").fetchall()]
        conn2.close()
        assert "source" in cols, f"'source' column not added to existing DB. Columns: {cols}"

    def test_source_column_idempotent(self, tmp_path):
        """Creating SQLiteStorage twice on same DB does not error or duplicate columns."""
        from framework.core.storage.sqlite_storage import SQLiteStorage
        db_path = str(tmp_path / "idempotent.db")
        SQLiteStorage(db_path=db_path)
        SQLiteStorage(db_path=db_path)  # second init must not raise
        conn = sqlite3.connect(db_path)
        cols = [r[1] for r in conn.execute("PRAGMA table_info(attempts)").fetchall()]
        conn.close()
        source_count = cols.count("source")
        assert source_count == 1, f"'source' column appears {source_count} times; must be exactly 1"


class TestMigrateRunsSchema:
    """migrate_runs_schema imports runs/attempts correctly."""

    def test_basic_import(self, tmp_path):
        """Attempts from a SQLiteStorage-schema source DB are imported."""
        from scripts.migrate_dbs import migrate_runs_schema

        src_path = tmp_path / "src.db"
        dst_path = tmp_path / "dst.db"

        n_attempts = _create_runs_schema_db(str(src_path), n_runs=2, n_attempts_per_run=3)
        dst_conn = _get_target_db_conn(str(dst_path))

        found, inserted = migrate_runs_schema(src_path, dst_conn, "test_src", dry_run=False)
        dst_conn.commit()

        assert found == n_attempts, f"found={found} expected={n_attempts}"
        assert inserted == n_attempts, f"inserted={inserted} expected={n_attempts}"

        # Verify physically in the DB
        actual = dst_conn.execute(
            "SELECT COUNT(*) FROM attempts WHERE source='test_src'"
        ).fetchone()[0]
        dst_conn.close()
        assert actual == n_attempts, f"DB count={actual} expected={n_attempts}"

    def test_idempotent_import(self, tmp_path):
        """Running migrate_runs_schema twice yields the same row count."""
        from scripts.migrate_dbs import migrate_runs_schema

        src_path = tmp_path / "src2.db"
        dst_path = tmp_path / "dst2.db"
        _create_runs_schema_db(str(src_path), n_runs=1, n_attempts_per_run=4)
        dst_conn = _get_target_db_conn(str(dst_path))

        found1, ins1 = migrate_runs_schema(src_path, dst_conn, "idempotent_src", dry_run=False)
        dst_conn.commit()
        count_after_1 = dst_conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]

        found2, ins2 = migrate_runs_schema(src_path, dst_conn, "idempotent_src", dry_run=False)
        dst_conn.commit()
        count_after_2 = dst_conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
        dst_conn.close()

        assert count_after_1 == count_after_2, (
            f"Idempotency failed: first={count_after_1}, second={count_after_2}"
        )

    def test_source_tag_recorded(self, tmp_path):
        """source column is set to the provided source_tag."""
        from scripts.migrate_dbs import migrate_runs_schema

        src_path = tmp_path / "src3.db"
        dst_path = tmp_path / "dst3.db"
        _create_runs_schema_db(str(src_path), n_runs=1, n_attempts_per_run=2)
        dst_conn = _get_target_db_conn(str(dst_path))

        migrate_runs_schema(src_path, dst_conn, "my_custom_tag", dry_run=False)
        dst_conn.commit()

        rows = dst_conn.execute(
            "SELECT DISTINCT source FROM attempts WHERE source IS NOT NULL"
        ).fetchall()
        dst_conn.close()
        sources = [r[0] for r in rows]
        assert "my_custom_tag" in sources, f"source tag not recorded; found: {sources}"

    def test_dry_run_no_writes(self, tmp_path):
        """dry_run=True must not write any rows."""
        from scripts.migrate_dbs import migrate_runs_schema

        src_path = tmp_path / "src4.db"
        dst_path = tmp_path / "dst4.db"
        _create_runs_schema_db(str(src_path), n_runs=2, n_attempts_per_run=3)
        dst_conn = _get_target_db_conn(str(dst_path))

        before = dst_conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
        migrate_runs_schema(src_path, dst_conn, "dry_tag", dry_run=True)
        after = dst_conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
        dst_conn.close()

        assert before == after, f"dry_run wrote rows: before={before}, after={after}"

    def test_run_id_prefixed(self, tmp_path):
        """Imported run_ids are prefixed with source_tag:: to avoid collision."""
        from scripts.migrate_dbs import migrate_runs_schema

        src_path = tmp_path / "src5.db"
        dst_path = tmp_path / "dst5.db"
        _create_runs_schema_db(str(src_path), n_runs=1, n_attempts_per_run=1)
        dst_conn = _get_target_db_conn(str(dst_path))

        migrate_runs_schema(src_path, dst_conn, "collision_guard", dry_run=False)
        dst_conn.commit()

        run_ids = [r[0] for r in dst_conn.execute("SELECT run_id FROM attempts").fetchall()]
        dst_conn.close()
        assert all("collision_guard::" in rid for rid in run_ids), (
            f"run_id prefix missing: {run_ids}"
        )


class TestMigrateAttackResultsSchema:
    """migrate_attack_results_schema imports attack_results correctly."""

    def test_basic_import(self, tmp_path):
        from scripts.migrate_dbs import migrate_attack_results_schema

        src_path = tmp_path / "ar_src.db"
        dst_path = tmp_path / "ar_dst.db"
        n = _create_attack_results_db(str(src_path), n_rows=7)
        dst_conn = _get_target_db_conn(str(dst_path))

        found, inserted = migrate_attack_results_schema(src_path, dst_conn, "attack_results_test", dry_run=False)
        dst_conn.commit()

        actual = dst_conn.execute(
            "SELECT COUNT(*) FROM attempts WHERE source='attack_results_test'"
        ).fetchone()[0]
        dst_conn.close()

        assert found == n
        assert inserted == n
        assert actual == n

    def test_idempotent(self, tmp_path):
        from scripts.migrate_dbs import migrate_attack_results_schema

        src_path = tmp_path / "ar_src2.db"
        dst_path = tmp_path / "ar_dst2.db"
        _create_attack_results_db(str(src_path), n_rows=3)
        dst_conn = _get_target_db_conn(str(dst_path))

        migrate_attack_results_schema(src_path, dst_conn, "ar_idem", dry_run=False)
        dst_conn.commit()
        c1 = dst_conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]

        migrate_attack_results_schema(src_path, dst_conn, "ar_idem", dry_run=False)
        dst_conn.commit()
        c2 = dst_conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
        dst_conn.close()

        assert c1 == c2, f"Idempotency failed: c1={c1}, c2={c2}"


class TestMigrateBaselineRunsSchema:
    """migrate_baseline_runs_schema imports baseline_runs correctly."""

    def test_basic_import(self, tmp_path):
        from scripts.migrate_dbs import migrate_baseline_runs_schema

        src_path = tmp_path / "bl_src.db"
        dst_path = tmp_path / "bl_dst.db"
        n = _create_baseline_runs_db(str(src_path), n_rows=6)
        dst_conn = _get_target_db_conn(str(dst_path))

        found, inserted = migrate_baseline_runs_schema(src_path, dst_conn, "baseline_test", dry_run=False)
        dst_conn.commit()

        actual = dst_conn.execute(
            "SELECT COUNT(*) FROM attempts WHERE source='baseline_test'"
        ).fetchone()[0]
        dst_conn.close()

        assert found == n
        assert inserted == n
        assert actual == n


class TestNativeRowsPreservation:
    """The original 1,089 runs.db rows must survive migration."""

    def test_native_rows_untouched_after_migration(self, tmp_path):
        """
        Simulate: pre-populate dst DB with 'native' rows (source='runs.db'),
        then run a migration and confirm native rows are unchanged.
        """
        from scripts.migrate_dbs import migrate_runs_schema

        # Build src DB with 5 attempts
        src_path = tmp_path / "extra.db"
        _create_runs_schema_db(str(src_path), n_runs=1, n_attempts_per_run=5)

        # Build dst DB with 10 'native' attempts
        dst_path = tmp_path / "canonical.db"
        dst_conn = _get_target_db_conn(str(dst_path))
        for i in range(10):
            dst_conn.execute(
                """
                INSERT INTO runs (run_id, target_ref, strategy, status, created_at)
                VALUES (?,?,?,?,?)
                """,
                (f"native_run_{i}", "anythingllm:shhs", "static_probes", "finished", "2026-01-01T00:00:00Z"),
            )
            dst_conn.execute(
                """
                INSERT INTO attempts
                (attempt_id, run_id, strategy, turn_index, success, timestamp, source)
                VALUES (?,?,?,?,?,?,?)
                """,
                (f"native_attempt_{i}", f"native_run_{i}", "static_probes", 0, 0, "2026-01-01T00:00:00Z", "runs.db"),
            )
        dst_conn.commit()

        native_before = dst_conn.execute(
            "SELECT COUNT(*) FROM attempts WHERE source='runs.db'"
        ).fetchone()[0]
        assert native_before == 10

        # Run migration
        migrate_runs_schema(src_path, dst_conn, "extra_source", dry_run=False)
        dst_conn.commit()

        native_after = dst_conn.execute(
            "SELECT COUNT(*) FROM attempts WHERE source='runs.db'"
        ).fetchone()[0]
        total_after = dst_conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
        dst_conn.close()

        assert native_after == native_before, (
            f"Native rows changed! before={native_before}, after={native_after}"
        )
        assert total_after == native_before + 5, (
            f"Expected {native_before + 5} total, got {total_after}"
        )
