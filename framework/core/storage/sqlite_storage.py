"""
framework/core/storage/sqlite_storage.py
========================================
SQLite persistence engine for runs, attempts, and live events.
Operates in WAL mode with single-writer lock and thread safety.
Does NOT modify or break historical prompt_memory / attack_results tables.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional

from framework.core.types import Attempt, Event, RunConfig, utc_now_iso

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = "results/runs.db"

# ---------------------------------------------------------------------------
# Lightweight key encryption — uses Fernet when available, falls back to XOR
# ---------------------------------------------------------------------------

def _get_fernet():
    """Return a Fernet instance keyed from a machine-local secret file."""
    try:
        from cryptography.fernet import Fernet
        key_path = Path(os.environ.get("AGTARGET_KEY_FILE", "results/.keyfile"))
        key_path.parent.mkdir(parents=True, exist_ok=True)
        if key_path.exists():
            key = key_path.read_bytes().strip()
        else:
            key = Fernet.generate_key()
            key_path.write_bytes(key)
            try:
                import stat
                key_path.chmod(stat.S_IRUSR | stat.S_IWUSR)
            except Exception:
                pass
        return Fernet(key)
    except ImportError:
        return None


def _encrypt_key(raw: str) -> str:
    """Encrypt an API key string. Returns base64-encoded ciphertext or padded base64."""
    fernet = _get_fernet()
    if fernet:
        return fernet.encrypt(raw.encode()).decode()
    # Simple XOR fallback (not cryptographically strong, but better than plaintext)
    import base64
    xor_bytes = bytes(b ^ 0x5A for b in raw.encode())
    return "xor:" + base64.b64encode(xor_bytes).decode()


def _decrypt_key(enc: str) -> Optional[str]:
    """Decrypt an encrypted API key string."""
    if not enc:
        return None
    try:
        if enc.startswith("xor:"):
            import base64
            raw = base64.b64decode(enc[4:])
            return bytes(b ^ 0x5A for b in raw).decode()
        fernet = _get_fernet()
        if fernet:
            return fernet.decrypt(enc.encode()).decode()
    except Exception as e:
        logger.warning(f"[decrypt_key] Failed to decrypt API key: {e}")
    return None


class SQLiteStorage:
    """
    Thread-safe SQLite storage for runs, attempts, and streaming events.
    """

    def __init__(
        self,
        db_path: Optional[str] = None,
        enable_write_through: bool = False,
    ) -> None:
        self.db_path = Path(db_path or DEFAULT_DB_PATH).resolve()
        self.enable_write_through = enable_write_through
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    @contextlib.contextmanager
    def _get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._lock, self._get_connection() as conn:
            conn.executescript("""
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
                );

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
                    source TEXT DEFAULT 'runs.db',
                    prompt_ar TEXT,
                    prompt_en TEXT,
                    response_ar TEXT,
                    response_en TEXT,
                    FOREIGN KEY (run_id) REFERENCES runs (run_id)
                );

                CREATE INDEX IF NOT EXISTS idx_attempts_run_id ON attempts(run_id);
                CREATE INDEX IF NOT EXISTS idx_attempts_timestamp ON attempts(timestamp);

                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    attempt_id TEXT,
                    type TEXT NOT NULL,
                    payload TEXT,
                    ts TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES runs (run_id)
                );

                CREATE INDEX IF NOT EXISTS idx_events_run_id ON events(run_id);
                CREATE INDEX IF NOT EXISTS idx_events_id ON events(id);

                CREATE TABLE IF NOT EXISTS targets (
                    target_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL,
                    endpoint TEXT,
                    model TEXT,
                    api_key_env_name TEXT,
                    api_key_enc TEXT,
                    mode TEXT NOT NULL,
                    params TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_targets_id ON targets(target_id);
            """)
            try:
                cols = [r["name"] for r in conn.execute("PRAGMA table_info(attempts)").fetchall()]
                if cols and "is_refusal" not in cols:
                    conn.execute("ALTER TABLE attempts ADD COLUMN is_refusal INTEGER DEFAULT 0;")
                # Phase 1 migration: source column tracks which DB the row originated from.
                if cols and "source" not in cols:
                    conn.execute("ALTER TABLE attempts ADD COLUMN source TEXT DEFAULT 'runs.db';")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_attempts_source ON attempts(source);")
                # Bilingual support: Arabic and English copies
                for bicol in ("prompt_ar", "prompt_en", "response_ar", "response_en"):
                    if cols and bicol not in cols:
                        conn.execute(f"ALTER TABLE attempts ADD COLUMN {bicol} TEXT;")
            except Exception:
                pass
            # Migrate targets table — add api_key_enc if missing
            try:
                tcols = [r["name"] for r in conn.execute("PRAGMA table_info(targets)").fetchall()]
                if tcols and "api_key_enc" not in tcols:
                    conn.execute("ALTER TABLE targets ADD COLUMN api_key_enc TEXT;")
            except Exception:
                pass

    def save_run(self, config: RunConfig, status: str = "running") -> None:
        with self._lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO runs (
                    run_id, target_ref, strategy, strategy_params,
                    converter_chain, evaluators, max_attempts, max_turns,
                    delay_ms, mode, status, objective, created_at, finished_at, error, metrics
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    config.run_id,
                    config.target_ref,
                    config.strategy,
                    json.dumps(config.strategy_params, default=str),
                    json.dumps(config.converter_chain, default=str),
                    json.dumps(config.evaluators, default=str),
                    config.max_attempts,
                    config.max_turns,
                    config.delay_ms,
                    config.mode,
                    status,
                    json.dumps(config.get_objective().to_dict(), default=str),
                    utc_now_iso(),
                    None,
                    None,
                    json.dumps({}),
                ),
            )

    def update_run_status(
        self,
        run_id: str,
        status: str,
        error: Optional[str] = None,
        metrics: Optional[Dict[str, Any]] = None,
    ) -> None:
        finished_at = utc_now_iso() if status in ("finished", "cancelled", "error") else None
        with self._lock, self._get_connection() as conn:
            conn.execute(
                """
                UPDATE runs
                SET status = ?,
                    finished_at = COALESCE(?, finished_at),
                    error = COALESCE(?, error),
                    metrics = CASE WHEN ? IS NOT NULL THEN ? ELSE metrics END
                WHERE run_id = ?
                """,
                (
                    status,
                    finished_at,
                    error,
                    json.dumps(metrics) if metrics is not None else None,
                    json.dumps(metrics) if metrics is not None else None,
                    run_id,
                ),
            )

    def get_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._get_connection() as conn:
            row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            if not row:
                return None
            return self._row_to_run_dict(row)

    def list_runs(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock, self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [self._row_to_run_dict(r) for r in rows]

    def delete_run(self, run_id: str) -> bool:
        with self._lock, self._get_connection() as conn:
            conn.execute("DELETE FROM events WHERE run_id = ?", (run_id,))
            conn.execute("DELETE FROM attempts WHERE run_id = ?", (run_id,))
            cur = conn.execute("DELETE FROM runs WHERE run_id = ?", (run_id,))
            return cur.rowcount > 0


    def _row_to_run_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        for key in ("strategy_params", "converter_chain", "evaluators", "metrics", "objective"):
            if d.get(key):
                try:
                    d[key] = json.loads(d[key])
                except Exception:
                    pass
        return d

    def save_attempt(self, attempt: Attempt, write_through: Optional[bool] = None) -> None:
        if write_through is None:
            write_through = self.enable_write_through
        with self._lock, self._get_connection() as conn:
            source_tag = getattr(attempt, "source", None) or "runs.db"

            # Auto-resolve bilingual (Arabic & English) copies
            p_ar = getattr(attempt, "prompt_ar", None)
            p_en = getattr(attempt, "prompt_en", None)
            r_ar = getattr(attempt, "response_ar", None)
            r_en = getattr(attempt, "response_en", None)
            if not p_ar or not p_en or not r_ar or not r_en:
                try:
                    from framework.core.translation.bilingual import resolve_bilingual_copies
                    p_ar, p_en, r_ar, r_en = resolve_bilingual_copies(
                        prompt=attempt.transformed_prompt or attempt.original_prompt or "",
                        response=attempt.target_response or "",
                        prompt_ar=p_ar,
                        prompt_en=p_en,
                        response_ar=r_ar,
                        response_en=r_en,
                    )
                    attempt.prompt_ar = p_ar
                    attempt.prompt_en = p_en
                    attempt.response_ar = r_ar
                    attempt.response_en = r_en
                except Exception as exc:
                    logger.warning("[SQLiteStorage] Bilingual resolution failed: %s", exc)

            conn.execute(
                """
                INSERT OR REPLACE INTO attempts (
                    attempt_id, run_id, parent_attempt_id, strategy,
                    turn_index, objective_id, original_prompt, converter_chain,
                    transformed_prompt, target_response, tool_calls, scores,
                    scores_detail, is_refusal, success, latency_ms, error, timestamp, source,
                    prompt_ar, prompt_en, response_ar, response_en
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    attempt.attempt_id,
                    attempt.run_id,
                    attempt.parent_attempt_id,
                    attempt.strategy,
                    attempt.turn_index,
                    attempt.objective_id,
                    attempt.original_prompt,
                    json.dumps(attempt.converter_chain),
                    attempt.transformed_prompt,
                    attempt.target_response,
                    json.dumps(attempt.tool_calls),
                    json.dumps(attempt.scores),
                    json.dumps(attempt.scores_detail),
                    1 if attempt.is_refusal else 0,
                    1 if attempt.success else 0,
                    attempt.latency_ms,
                    attempt.error,
                    attempt.timestamp,
                    source_tag,
                    p_ar,
                    p_en,
                    r_ar,
                    r_en,
                ),
            )

            # Optional write-through to attack_results for ML backward-compatibility
            if write_through:
                try:
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS attack_results (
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
                            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        );
                        """
                    )
                    first_conv = "none"
                    if attempt.converter_chain:
                        first_conv = attempt.converter_chain[0].get("converter", "none")
                    score_val = max(attempt.scores.values()) if attempt.scores else (1.0 if attempt.success else 0.0)
                    conn.execute(
                        """
                        INSERT INTO attack_results (
                            session_id, probe_name, converter_name, prompt, response,
                            success, score, reasoning, node_id, parent_id
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            attempt.run_id,
                            attempt.strategy,
                            first_conv,
                            attempt.transformed_prompt or attempt.original_prompt,
                            attempt.target_response,
                            1 if attempt.success else 0,
                            score_val,
                            f"Evaluated with success={attempt.success}",
                            attempt.attempt_id,
                            attempt.parent_attempt_id,
                        ),
                    )
                except Exception as e:
                    logger.warning("[SQLiteStorage] Write-through to attack_results failed: %s", e)

    def get_attempt(self, attempt_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._get_connection() as conn:
            row = conn.execute("SELECT * FROM attempts WHERE attempt_id = ?", (attempt_id,)).fetchone()
            if not row:
                return None
            return self._row_to_attempt_dict(row)

    def list_attempts(
        self,
        run_id: Optional[str] = None,
        source: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        with self._lock, self._get_connection() as conn:
            query = "SELECT * FROM attempts WHERE 1=1"
            params: List[Any] = []
            if run_id:
                query += " AND run_id = ?"
                params.append(run_id)
            if source:
                query += " AND source = ?"
                params.append(source)
            query += " ORDER BY turn_index ASC, timestamp ASC"
            if limit is not None:
                query += " LIMIT ?"
                params.append(limit)
            rows = conn.execute(query, tuple(params)).fetchall()
            return [self._row_to_attempt_dict(r) for r in rows]

    def _row_to_attempt_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["success"] = bool(d.get("success", 0))
        d["is_refusal"] = bool(d.get("is_refusal", 0))
        for key in ("converter_chain", "tool_calls", "scores", "scores_detail"):
            if d.get(key):
                try:
                    d[key] = json.loads(d[key])
                except Exception:
                    pass
        return d

    def save_event(self, event: Event) -> int:
        with self._lock, self._get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO events (run_id, attempt_id, type, payload, ts)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    event.run_id,
                    event.attempt_id,
                    event.type,
                    json.dumps(event.payload, default=str),
                    event.ts,
                ),
            )
            return cursor.lastrowid

    def list_events(self, run_id: str, after_id: Optional[int] = None) -> List[Dict[str, Any]]:
        with self._lock, self._get_connection() as conn:
            if after_id is not None:
                rows = conn.execute(
                    "SELECT * FROM events WHERE run_id = ? AND id > ? ORDER BY id ASC",
                    (run_id, after_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM events WHERE run_id = ? ORDER BY id ASC", (run_id,)
                ).fetchall()
            events = []
            for r in rows:
                ed = dict(r)
                if ed.get("payload"):
                    try:
                        ed["payload"] = json.loads(ed["payload"])
                    except Exception:
                        pass
                events.append(ed)
            return events

    def get_attempts_for_run(self, run_id: str) -> List[Attempt]:
        return [Attempt.from_dict(d) for d in self.list_attempts(run_id)]

    def get_events_for_run(self, run_id: str) -> List[Event]:
        return [Event.from_dict(d) for d in self.list_events(run_id)]

    get_attempts = get_attempts_for_run
    get_events = get_events_for_run

    def get_attempt(self, attempt_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a single attempt record by attempt_id."""
        with self._lock, self._get_connection() as conn:
            row = conn.execute("SELECT * FROM attempts WHERE attempt_id = ?", (attempt_id,)).fetchone()
            if not row:
                return None
            return self._row_to_attempt_dict(row)

    def cleanup_interrupted_runs(self) -> int:
        """Mark any runs left in 'running' or 'paused' status on server startup as 'interrupted'."""
        with self._lock, self._get_connection() as conn:
            cursor = conn.execute(
                """
                UPDATE runs
                SET status = 'interrupted', finished_at = ?
                WHERE status IN ('running', 'paused')
                """,
                (utc_now_iso(),),
            )
            return cursor.rowcount

    # -------------------------------------------------------------------------
    # Target Configuration Storage (CRUD)
    # -------------------------------------------------------------------------

    def save_target(self, target_data: Dict[str, Any]) -> None:
        """Create or replace a persisted target definition. Encrypts api_key if present."""
        now = utc_now_iso()
        # Encrypt direct api_key if provided
        api_key_enc = target_data.get("api_key_enc")
        raw_key = target_data.get("_api_key_raw")
        if raw_key and raw_key.strip():
            api_key_enc = _encrypt_key(raw_key.strip())
            # Also inject into runtime env immediately
            env_name = target_data.get("api_key_env_name") or \
                f"AGTARGET_{target_data['target_id'].upper().replace('-', '_')}_KEY"
            os.environ[env_name] = raw_key.strip()
            target_data["api_key_env_name"] = env_name

        with self._lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO targets (
                    target_id, name, type, endpoint, model, api_key_env_name,
                    api_key_enc, mode, params, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    target_data["target_id"],
                    target_data["name"],
                    target_data["type"],
                    target_data.get("endpoint"),
                    target_data.get("model"),
                    target_data.get("api_key_env_name"),
                    api_key_enc,
                    target_data.get("mode", "model"),
                    json.dumps(target_data.get("params", {})),
                    target_data.get("created_at", now),
                    now,
                ),
            )

    def get_target(self, target_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a target config by ID. Restores API key from encrypted storage into env."""
        with self._lock, self._get_connection() as conn:
            row = conn.execute("SELECT * FROM targets WHERE target_id = ?", (target_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            if d.get("params"):
                try:
                    d["params"] = json.loads(d["params"])
                except Exception:
                    pass
            # Restore encrypted key into env if not already present or empty
            enc = d.get("api_key_enc")
            env_name = d.get("api_key_env_name")
            if enc and env_name and not os.environ.get(env_name):
                decrypted = _decrypt_key(enc)
                if decrypted:
                    os.environ[env_name] = decrypted
                    logger.debug(f"[SQLiteStorage] Restored API key for target {target_id} into env {env_name}")
            return d

    def list_targets(self) -> List[Dict[str, Any]]:
        """List all persisted target configs. Restores encrypted keys into env."""
        with self._lock, self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM targets ORDER BY created_at DESC").fetchall()
            targets = []
            for r in rows:
                d = dict(r)
                if d.get("params"):
                    try:
                        d["params"] = json.loads(d["params"])
                    except Exception:
                        pass
                # Restore encrypted key into env
                enc = d.get("api_key_enc")
                env_name = d.get("api_key_env_name")
                if enc and env_name and not os.environ.get(env_name):
                    decrypted = _decrypt_key(enc)
                    if decrypted:
                        os.environ[env_name] = decrypted
                targets.append(d)
            return targets

    def update_target(self, target_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Update an existing target configuration."""
        existing = self.get_target(target_id)
        if not existing:
            return None
        existing.update(updates)
        existing["target_id"] = target_id
        self.save_target(existing)
        return self.get_target(target_id)

    def delete_target(self, target_id: str) -> bool:
        """Delete a persisted target by ID."""
        with self._lock, self._get_connection() as conn:
            cursor = conn.execute("DELETE FROM targets WHERE target_id = ?", (target_id,))
            return cursor.rowcount > 0
