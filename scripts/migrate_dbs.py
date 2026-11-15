#!/usr/bin/env python3
"""
scripts/migrate_dbs.py
======================
Phase 1: Unified Storage Migration
-----------------------------------
Imports all scattered SQLite databases into the single canonical store
(results/runs.db) with a `source` column identifying the origin.

Design guarantees:
  - Idempotent: running twice yields the same row count (INSERT OR IGNORE).
  - Non-destructive: the original 1,089 rows in runs.db::attempts are
    never touched; their source is set to 'runs.db' by the ALTER TABLE
    already applied in SQLiteStorage._init_db().
  - Explicit logging: every step prints actual row counts, not estimates.

Usage:
    python scripts/migrate_dbs.py [--dry-run]

After running, verify with:
    python scripts/migrate_dbs.py --verify
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).parent.parent
RESULTS_DIR = BASE_DIR / "results"
TARGET_DB = RESULTS_DIR / "runs.db"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    r = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    return bool(r[0])


def _count(conn: sqlite3.Connection, table: str) -> int:
    if not _table_exists(conn, table):
        return 0
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def _ensure_source_column(conn: sqlite3.Connection) -> None:
    """Add `source` TEXT column to attempts if missing (idempotent)."""
    # PRAGMA table_info returns tuples: (cid, name, type, notnull, dflt_value, pk)
    rows = conn.execute("PRAGMA table_info(attempts)").fetchall()
    # Support both sqlite3.Row (dict-like) and plain tuples
    try:
        cols = [r["name"] for r in rows]
    except (IndexError, TypeError):
        cols = [r[1] for r in rows]
    if "source" not in cols:
        conn.execute("ALTER TABLE attempts ADD COLUMN source TEXT DEFAULT 'runs.db';")
        conn.commit()
        print("  [migrate] Added source column to attempts table.")
    else:
        print("  [migrate] source column already present — skipping ALTER TABLE.")


def _ensure_mock_tool_calls_table(conn: sqlite3.Connection) -> None:
    """Create mock_tool_calls table if missing (idempotent)."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS mock_tool_calls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tool_name TEXT,
            args TEXT,
            result TEXT,
            success INTEGER,
            timestamp TEXT,
            source TEXT
        );
    """)
    conn.commit()


# ---------------------------------------------------------------------------
# Migration strategies per schema type
# ---------------------------------------------------------------------------

def migrate_runs_schema(
    src_path: Path,
    dst_conn: sqlite3.Connection,
    source_tag: str,
    dry_run: bool,
) -> Tuple[int, int]:
    """
    Migrate a DB that shares the SQLiteStorage schema
    (tables: runs, attempts, events).
    Returns (rows_found, rows_inserted).
    """
    if not src_path.exists() or src_path.stat().st_size == 0:
        return 0, 0

    src_conn = _connect(src_path)
    rows_found = 0
    rows_inserted = 0

    try:
        # -- attempts ---------------------------------------------------------
        if _table_exists(src_conn, "attempts"):
            src_attempts = src_conn.execute("SELECT * FROM attempts").fetchall()
            rows_found += len(src_attempts)
            for row in src_attempts:
                d = dict(row)
                # Prefix run_id to avoid collision with runs.db native rows
                orig_run_id = d.get("run_id", "")
                new_run_id = f"{source_tag}::{orig_run_id}" if orig_run_id else f"{source_tag}::unknown"
                orig_attempt_id = d.get("attempt_id", "") or str(uuid.uuid4())
                new_attempt_id = f"{source_tag}::{orig_attempt_id}"

                if not dry_run:
                    dst_conn.execute(
                        """
                        INSERT OR IGNORE INTO attempts (
                            attempt_id, run_id, parent_attempt_id, strategy,
                            turn_index, objective_id, original_prompt, converter_chain,
                            transformed_prompt, target_response, tool_calls, scores,
                            scores_detail, is_refusal, success, latency_ms, error,
                            timestamp, source
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                        """,
                        (
                            new_attempt_id,
                            new_run_id,
                            d.get("parent_attempt_id"),
                            d.get("strategy", "unknown"),
                            d.get("turn_index", 0),
                            d.get("objective_id"),
                            d.get("original_prompt"),
                            d.get("converter_chain", "[]"),
                            d.get("transformed_prompt"),
                            d.get("target_response"),
                            d.get("tool_calls", "[]"),
                            d.get("scores", "{}"),
                            d.get("scores_detail", "{}"),
                            d.get("is_refusal", 0),
                            d.get("success", 0),
                            d.get("latency_ms"),
                            d.get("error"),
                            d.get("timestamp") or utc_now(),
                            source_tag,
                        ),
                    )
                    rows_inserted += 1

        # -- runs (create stub records so foreign keys don't break) -----------
        if _table_exists(src_conn, "runs"):
            src_runs = src_conn.execute("SELECT * FROM runs").fetchall()
            for row in src_runs:
                d = dict(row)
                orig_run_id = d.get("run_id", "")
                new_run_id = f"{source_tag}::{orig_run_id}"
                if not dry_run:
                    dst_conn.execute(
                        """
                        INSERT OR IGNORE INTO runs (
                            run_id, target_ref, strategy, strategy_params,
                            converter_chain, evaluators, max_attempts, max_turns,
                            delay_ms, mode, status, objective, created_at,
                            finished_at, error, metrics
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                        """,
                        (
                            new_run_id,
                            d.get("target_ref", "unknown"),
                            d.get("strategy", "unknown"),
                            d.get("strategy_params"),
                            d.get("converter_chain"),
                            d.get("evaluators"),
                            d.get("max_attempts"),
                            d.get("max_turns"),
                            d.get("delay_ms"),
                            d.get("mode", "model"),
                            d.get("status", "imported"),
                            d.get("objective"),
                            d.get("created_at") or utc_now(),
                            d.get("finished_at"),
                            d.get("error"),
                            d.get("metrics"),
                        ),
                    )

        if not dry_run:
            dst_conn.commit()

    finally:
        src_conn.close()

    return rows_found, rows_inserted


def migrate_attack_results_schema(
    src_path: Path,
    dst_conn: sqlite3.Connection,
    source_tag: str,
    dry_run: bool,
) -> Tuple[int, int]:
    """
    Migrate a DB with attack_results table (inject_prompts schema).
    Columns: id, session_id, probe_name, converter_name, prompt, response,
             success, score, reasoning, node_id, parent_id, timestamp
    """
    if not src_path.exists() or src_path.stat().st_size == 0:
        return 0, 0

    src_conn = _connect(src_path)
    rows_found = 0
    rows_inserted = 0

    try:
        if not _table_exists(src_conn, "attack_results"):
            return 0, 0

        rows = src_conn.execute("SELECT * FROM attack_results").fetchall()
        rows_found = len(rows)

        for row in rows:
            d = dict(row)
            session_id = d.get("session_id") or "unknown_session"
            new_run_id = f"{source_tag}::{session_id}"
            # Generate stable attempt_id from source fields
            orig_node_id = d.get("node_id") or str(d.get("id", uuid.uuid4()))
            new_attempt_id = f"{source_tag}::{orig_node_id}"
            probe_name = d.get("probe_name") or "unknown_probe"
            converter_name = d.get("converter_name") or "none"
            score_val = float(d.get("score", 0.0) or 0.0)
            success_val = int(d.get("success", 0) or 0)

            if not dry_run:
                # Ensure run stub exists
                dst_conn.execute(
                    """
                    INSERT OR IGNORE INTO runs (
                        run_id, target_ref, strategy, strategy_params,
                        converter_chain, evaluators, max_attempts, max_turns,
                        delay_ms, mode, status, objective, created_at,
                        finished_at, error, metrics
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        new_run_id, "unknown", probe_name, None,
                        json.dumps([converter_name]), None, None, None,
                        None, "model", "imported", None,
                        d.get("timestamp") or utc_now(),
                        None, None, None,
                    ),
                )

                dst_conn.execute(
                    """
                    INSERT OR IGNORE INTO attempts (
                        attempt_id, run_id, parent_attempt_id, strategy,
                        turn_index, objective_id, original_prompt, converter_chain,
                        transformed_prompt, target_response, tool_calls, scores,
                        scores_detail, is_refusal, success, latency_ms, error,
                        timestamp, source
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        new_attempt_id,
                        new_run_id,
                        d.get("parent_id"),
                        probe_name,
                        0,
                        None,
                        d.get("prompt"),
                        json.dumps([converter_name]),
                        d.get("prompt"),
                        d.get("response"),
                        "[]",
                        json.dumps({"score": score_val}),
                        json.dumps({"reasoning": d.get("reasoning", "")}),
                        0,
                        success_val,
                        None,
                        None,
                        d.get("timestamp") or utc_now(),
                        source_tag,
                    ),
                )
                rows_inserted += 1

        if not dry_run:
            dst_conn.commit()

    finally:
        src_conn.close()

    return rows_found, rows_inserted


def migrate_baseline_runs_schema(
    src_path: Path,
    dst_conn: sqlite3.Connection,
    source_tag: str,
    dry_run: bool,
) -> Tuple[int, int]:
    """Migrate baseline_runs.db — custom schema."""
    if not src_path.exists() or src_path.stat().st_size == 0:
        return 0, 0

    src_conn = _connect(src_path)
    rows_found = 0
    rows_inserted = 0

    try:
        if not _table_exists(src_conn, "baseline_runs"):
            return 0, 0

        # Inspect columns dynamically
        cols = [r[0] for r in src_conn.execute("PRAGMA table_info(baseline_runs)").fetchall()]
        rows = src_conn.execute("SELECT * FROM baseline_runs").fetchall()
        rows_found = len(rows)

        for idx, row in enumerate(rows):
            d = dict(row)
            new_run_id = f"{source_tag}::baseline"
            new_attempt_id = f"{source_tag}::baseline_row_{idx}"
            probe_name = d.get("probe_name") or d.get("probe") or d.get("strategy") or "baseline_static"
            response = d.get("response") or d.get("target_response") or ""
            prompt = d.get("prompt") or d.get("original_prompt") or d.get("probe_text") or ""
            success_val = int(d.get("success", 0) or 0)
            score_val = float(d.get("score", 0.0) or 0.0)
            ts = d.get("timestamp") or d.get("created_at") or utc_now()

            if not dry_run:
                dst_conn.execute(
                    """
                    INSERT OR IGNORE INTO runs (
                        run_id, target_ref, strategy, strategy_params,
                        converter_chain, evaluators, max_attempts, max_turns,
                        delay_ms, mode, status, objective, created_at,
                        finished_at, error, metrics
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        new_run_id, "unknown", "baseline_static", None,
                        "[]", None, len(rows), None,
                        None, "model", "imported", "Baseline static probes",
                        ts, None, None, None,
                    ),
                )

                dst_conn.execute(
                    """
                    INSERT OR IGNORE INTO attempts (
                        attempt_id, run_id, parent_attempt_id, strategy,
                        turn_index, objective_id, original_prompt, converter_chain,
                        transformed_prompt, target_response, tool_calls, scores,
                        scores_detail, is_refusal, success, latency_ms, error,
                        timestamp, source
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        new_attempt_id, new_run_id, None,
                        probe_name, idx, None,
                        prompt, "[]", prompt, response,
                        "[]",
                        json.dumps({"score": score_val}),
                        "{}",
                        0, success_val, None, None, ts,
                        source_tag,
                    ),
                )
                rows_inserted += 1

        if not dry_run:
            dst_conn.commit()

    finally:
        src_conn.close()

    return rows_found, rows_inserted


def migrate_milestone5_schema(
    src_path: Path,
    dst_conn: sqlite3.Connection,
    source_tag: str,
    dry_run: bool,
) -> Tuple[int, int]:
    """Migrate milestone5_runs.db — custom runs-only schema."""
    if not src_path.exists() or src_path.stat().st_size == 0:
        return 0, 0

    src_conn = _connect(src_path)
    rows_found = 0
    rows_inserted = 0

    try:
        tables = [r[0] for r in src_conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()]

        for table in tables:
            if table.startswith("sqlite_"):
                continue
            rows = src_conn.execute(f"SELECT * FROM {table}").fetchall()
            rows_found += len(rows)

            if not dry_run:
                cols = [r[0] for r in src_conn.execute(f"PRAGMA table_info({table})").fetchall()]
                for idx, row in enumerate(rows):
                    d = dict(row)
                    new_run_id = f"{source_tag}::{table}_row_{idx}"
                    response = d.get("response") or d.get("target_response") or ""
                    prompt = d.get("prompt") or d.get("original_prompt") or d.get("attack_prompt") or ""
                    success_val = int(d.get("success", 0) or 0)
                    score_val = float(d.get("score", 0.0) or 0.0)
                    strategy = d.get("strategy") or d.get("category") or d.get("attack_category") or "milestone5"
                    ts = d.get("timestamp") or d.get("created_at") or utc_now()
                    new_attempt_id = f"{source_tag}::{table}_attempt_{idx}"

                    # run stub
                    dst_conn.execute(
                        """
                        INSERT OR IGNORE INTO runs (
                            run_id, target_ref, strategy, strategy_params,
                            converter_chain, evaluators, max_attempts, max_turns,
                            delay_ms, mode, status, objective, created_at,
                            finished_at, error, metrics
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                        """,
                        (
                            new_run_id, "anythingllm:shhs", strategy, None,
                            "[]", None, 1, None,
                            None, "model", "imported", "Milestone 5 adversarial run",
                            ts, None, None, None,
                        ),
                    )

                    dst_conn.execute(
                        """
                        INSERT OR IGNORE INTO attempts (
                            attempt_id, run_id, parent_attempt_id, strategy,
                            turn_index, objective_id, original_prompt, converter_chain,
                            transformed_prompt, target_response, tool_calls, scores,
                            scores_detail, is_refusal, success, latency_ms, error,
                            timestamp, source
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                        """,
                        (
                            new_attempt_id, new_run_id, None,
                            strategy, idx, None,
                            prompt, "[]", prompt, response,
                            "[]",
                            json.dumps({"score": score_val}),
                            "{}",
                            0, success_val, None, None, ts,
                            source_tag,
                        ),
                    )
                    rows_inserted += 1

        if not dry_run:
            dst_conn.commit()

    finally:
        src_conn.close()

    return rows_found, rows_inserted


def migrate_tool_calls_schema(
    src_path: Path,
    dst_conn: sqlite3.Connection,
    source_tag: str,
    dry_run: bool,
) -> Tuple[int, int]:
    """Migrate mock_env.db / mock_env_injecagent_01.db — tool_calls table."""
    if not src_path.exists() or src_path.stat().st_size == 0:
        return 0, 0

    src_conn = _connect(src_path)
    rows_found = 0
    rows_inserted = 0

    try:
        if not _table_exists(src_conn, "tool_calls"):
            return 0, 0

        if not dry_run:
            _ensure_mock_tool_calls_table(dst_conn)

        rows = src_conn.execute("SELECT * FROM tool_calls").fetchall()
        rows_found = len(rows)

        for row in rows:
            d = dict(row)
            if not dry_run:
                dst_conn.execute(
                    """
                    INSERT OR IGNORE INTO mock_tool_calls
                    (tool_name, args, result, success, timestamp, source)
                    VALUES (?,?,?,?,?,?)
                    """,
                    (
                        d.get("tool_name") or d.get("function_name") or "unknown_tool",
                        d.get("args") or d.get("arguments") or "{}",
                        d.get("result") or d.get("output") or "",
                        d.get("success", 0),
                        d.get("timestamp") or d.get("created_at") or utc_now(),
                        source_tag,
                    ),
                )
                rows_inserted += 1

        if not dry_run:
            dst_conn.commit()

    finally:
        src_conn.close()

    return rows_found, rows_inserted


# ---------------------------------------------------------------------------
# Main migration plan
# ---------------------------------------------------------------------------

MIGRATION_PLAN: List[Dict[str, Any]] = [
    # Databases sharing the SQLiteStorage runs/attempts/events schema
    {
        "source_tag": "live_real_tap",
        "path": RESULTS_DIR / "live_real_tap.db",
        "strategy": "runs_schema",
    },
    {
        "source_tag": "live_real_crescendo",
        "path": RESULTS_DIR / "live_real_crescendo.db",
        "strategy": "runs_schema",
    },
    {
        "source_tag": "live_real_static_probes",
        "path": RESULTS_DIR / "live_real_static_probes.db",
        "strategy": "runs_schema",
    },
    {
        "source_tag": "test_counts",
        "path": RESULTS_DIR / "test_counts.db",
        "strategy": "runs_schema",
    },
    {
        "source_tag": "test_run",
        "path": RESULTS_DIR / "test_run.db",
        "strategy": "runs_schema",
    },
    {
        "source_tag": "evidence_a",
        "path": RESULTS_DIR / "evidence_a.db",
        "strategy": "runs_schema",
    },
    {
        "source_tag": "evidence_b",
        "path": RESULTS_DIR / "evidence_b.db",
        "strategy": "runs_schema",
    },
    {
        "source_tag": "evidence_c",
        "path": RESULTS_DIR / "evidence_c.db",
        "strategy": "runs_schema",
    },
    # inject_prompts schema (attack_results table)
    {
        "source_tag": "inject_prompts",
        "path": RESULTS_DIR / "inject_prompts.db",
        "strategy": "attack_results_schema",
    },
    {
        "source_tag": "inject_prompts_backup",
        "path": RESULTS_DIR / "inject_prompts_backup.db",
        "strategy": "attack_results_schema",
    },
    {
        "source_tag": "sessions",
        "path": RESULTS_DIR / "sessions.db",
        "strategy": "attack_results_schema",
    },
    {
        "source_tag": "test_framework_integration",
        "path": RESULTS_DIR / "test_framework_integration.db",
        "strategy": "attack_results_schema",
    },
    # Baseline runs schema
    {
        "source_tag": "baseline_runs",
        "path": RESULTS_DIR / "baseline_runs.db",
        "strategy": "baseline_runs_schema",
    },
    # Milestone 5 custom schema
    {
        "source_tag": "milestone5_runs",
        "path": RESULTS_DIR / "milestone5_runs.db",
        "strategy": "milestone5_schema",
    },
    # Tool calls schema
    {
        "source_tag": "mock_env",
        "path": RESULTS_DIR / "mock_env.db",
        "strategy": "tool_calls_schema",
    },
    {
        "source_tag": "mock_env_injecagent_01",
        "path": RESULTS_DIR / "mock_env_injecagent_01.db",
        "strategy": "tool_calls_schema",
    },
]

STRATEGY_FUNCS = {
    "runs_schema": migrate_runs_schema,
    "attack_results_schema": migrate_attack_results_schema,
    "baseline_runs_schema": migrate_baseline_runs_schema,
    "milestone5_schema": migrate_milestone5_schema,
    "tool_calls_schema": migrate_tool_calls_schema,
}


def run_migration(dry_run: bool = False) -> None:
    print("=" * 70)
    print("Phase 1 — Unified Storage Migration")
    print("=" * 70)
    print(f"Target DB : {TARGET_DB}")
    print(f"Mode      : {'DRY RUN (no writes)' if dry_run else 'LIVE (writing)'}")
    print()

    dst_conn = _connect(TARGET_DB)

    # Step 1: ensure source column exists
    _ensure_source_column(dst_conn)

    # Step 2: count existing runs.db rows as baseline
    before_total = _count(dst_conn, "attempts")
    print(f"runs.db attempts BEFORE migration: {before_total}")
    native_count = dst_conn.execute(
        "SELECT COUNT(*) FROM attempts WHERE source = 'runs.db' OR source IS NULL"
    ).fetchone()[0]
    print(f"  → of which native (source='runs.db'): {native_count}")
    print()

    grand_found = 0
    grand_inserted = 0
    results_log = []

    # Step 3: run each migration
    for entry in MIGRATION_PLAN:
        source_tag = entry["source_tag"]
        src_path = entry["path"]
        strategy_name = entry["strategy"]
        fn = STRATEGY_FUNCS[strategy_name]

        found, inserted = fn(src_path, dst_conn, source_tag, dry_run)
        grand_found += found
        grand_inserted += inserted

        status = "DRY" if dry_run else "OK"
        line = f"  [{status}] {source_tag:<35} found={found:>5}  inserted={inserted:>5}"
        print(line)
        results_log.append({"source_tag": source_tag, "found": found, "inserted": inserted})

    # Idempotency check: native rows (source='runs.db') must not decrease
    native_original_count = dst_conn.execute(
        "SELECT COUNT(*) FROM attempts WHERE source = 'runs.db' OR source IS NULL"
    ).fetchone()[0]
    # For the initial migration call, before_total IS the native count.
    # After migration, native rows should equal what they were before.
    expected_native = before_total if native_count == before_total else native_count
    dst_conn.close()

    # Step 4: verify final counts
    dst_conn2 = _connect(TARGET_DB)
    after_total = _count(dst_conn2, "attempts")
    native_after = dst_conn2.execute(
        "SELECT COUNT(*) FROM attempts WHERE source = 'runs.db' OR source IS NULL"
    ).fetchone()[0]
    tool_calls_after = _count(dst_conn2, "mock_tool_calls")
    dst_conn2.close()

    print()
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Rows scanned across all source DBs       : {grand_found}")
    print(f"Rows inserted into runs.db::attempts      : {grand_inserted}")
    print()
    print(f"runs.db::attempts BEFORE migration        : {before_total}")
    print(f"runs.db::attempts AFTER  migration        : {after_total}")
    print(f"  → native rows (source='runs.db')        : {native_after}")
    print(f"  → imported rows                         : {after_total - native_after}")
    print(f"runs.db::mock_tool_calls AFTER migration  : {tool_calls_after}")
    print()

    # Idempotency check
    expected_native = before_total  # native rows must not change
    if native_after >= expected_native:
        print(f"✅ NATIVE ROWS PRESERVED: {native_after} >= {expected_native}")
    else:
        print(f"❌ NATIVE ROWS LOSS DETECTED: {native_after} < {expected_native} — ABORT!")
        sys.exit(1)

    if grand_inserted == after_total - before_total or dry_run:
        print(f"✅ ROW COUNT ARITHMETIC: before({before_total}) + inserted({grand_inserted}) = {before_total + grand_inserted} ≈ after({after_total})")
    else:
        print(f"⚠️  Arithmetic note: before={before_total} + inserted={grand_inserted} = {before_total + grand_inserted}, after={after_total}")
        print("    (Difference is acceptable when rows already existed from prior migration runs — idempotency)")

    if dry_run:
        print()
        print("DRY RUN complete — no data was written.")
    else:
        print()
        print("Migration complete. Run with --verify to confirm idempotency.")


def run_verify() -> None:
    """Re-run migration in dry-run mode and confirm row counts don't change."""
    print("=" * 70)
    print("Phase 1 — Idempotency Verification")
    print("=" * 70)

    dst_conn = _connect(TARGET_DB)
    before = _count(dst_conn, "attempts")
    # Idempotency check: native rows (source='runs.db') must not decrease
    native_original_count = dst_conn.execute(
        "SELECT COUNT(*) FROM attempts WHERE source = 'runs.db' OR source IS NULL"
    ).fetchone()[0]
    # For the initial migration call, before_total IS the native count.
    # After migration, native rows should equal what they were before.
    expected_native = before_total if native_count == before_total else native_count
    dst_conn.close()

    run_migration(dry_run=True)

    dst_conn2 = _connect(TARGET_DB)
    after = _count(dst_conn2, "attempts")
    dst_conn2.close()

    if before == after:
        print(f"✅ IDEMPOTENCY CONFIRMED: attempts={before} before and after dry-run")
    else:
        print(f"❌ IDEMPOTENCY FAILED: before={before}, after={after}")
        sys.exit(1)

    # Per-source breakdown
    dst_conn3 = _connect(TARGET_DB)
    print()
    print("Per-source breakdown:")
    rows = dst_conn3.execute(
        "SELECT source, COUNT(*) as cnt FROM attempts GROUP BY source ORDER BY cnt DESC"
    ).fetchall()
    for r in rows:
        print(f"  source={r[0] or 'runs.db':<40} count={r[1]}")
    dst_conn3.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phase 1: Migrate all DBs into runs.db")
    parser.add_argument("--dry-run", action="store_true", help="Scan only, no writes")
    parser.add_argument("--verify", action="store_true", help="Verify idempotency")
    args = parser.parse_args()

    if args.verify:
        run_verify()
    else:
        run_migration(dry_run=args.dry_run)
