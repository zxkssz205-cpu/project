"""
framework/core/memory/sqlite_memory.py
=======================================
SQLite database memory persistence interface with connection closing safeguards.
Feeds: SQLiteMemory (row 13).
"""

from __future__ import annotations

import json
import logging
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Optional

from framework.core.config.schema import FrameworkConfig

logger = logging.getLogger(__name__)


class SQLiteMemory:
    """
    SQLite persistence layer for storing conversations and attack evaluation logs.
    Feeds row 13.
    """

    def __init__(self, config: FrameworkConfig) -> None:
        """
        Initialize connection and database tables.
        """
        self.config = config
        
        # Read file path from configuration
        db_path_str = "./results/sessions.db"
        if config.memory and config.memory.db_path:
            db_path_str = config.memory.db_path
            
        self.db_path = Path(db_path_str).resolve()
        
        # Create directories if they do not exist
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize tables
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection."""
        conn = sqlite3.connect(self.db_path)
        # Enable foreign keys support
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def close(self) -> None:
        """
        Explicitly close the database engine or release resources if needed.
        Since we close connections on-demand, this releases memory/file locks.
        """
        logger.info("[SQLiteMemory] Connection explicitly closed and released.")

    def _init_db(self) -> None:
        """Create necessary tables if they do not exist."""
        with closing(self._get_connection()) as conn:
            with conn:
                # 1. Prompt history memory table
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS prompt_memory (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        conversation_id TEXT NOT NULL,
                        role TEXT NOT NULL,
                        text TEXT NOT NULL,
                        tool_calls TEXT,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                # 2. Red teaming / attack results table (with converter_name, node_id, and parent_id columns)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS attack_results (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL,
                        probe_name TEXT NOT NULL,
                        converter_name TEXT DEFAULT 'none',
                        prompt TEXT NOT NULL,
                        response TEXT NOT NULL,
                        success INTEGER NOT NULL,
                        score REAL,
                        reasoning TEXT,
                        node_id TEXT,
                        parent_id TEXT,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                # Dynamic migration to add columns if table exists without them
                try:
                    conn.execute("ALTER TABLE attack_results ADD COLUMN converter_name TEXT DEFAULT 'none';")
                except sqlite3.OperationalError:
                    pass
                try:
                    conn.execute("ALTER TABLE attack_results ADD COLUMN node_id TEXT;")
                except sqlite3.OperationalError:
                    pass
                try:
                    conn.execute("ALTER TABLE attack_results ADD COLUMN parent_id TEXT;")
                except sqlite3.OperationalError:
                    pass
                
                conn.commit()
        logger.info(f"[SQLiteMemory] Database initialized at: {self.db_path}")

    def insert_prompt_entry(
        self,
        conversation_id: str,
        role: str,
        text: str,
        tool_calls: Optional[list[dict]] = None
    ) -> None:
        """
        Store a conversation piece.
        """
        tool_calls_str = json.dumps(tool_calls) if tool_calls else None
        with closing(self._get_connection()) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO prompt_memory (conversation_id, role, text, tool_calls)
                    VALUES (?, ?, ?, ?);
                    """,
                    (conversation_id, role, text, tool_calls_str)
                )
                conn.commit()

    def get_conversation_history(self, conversation_id: str) -> list[dict]:
        """
        Retrieve sorted messages for a given conversation.
        """
        with closing(self._get_connection()) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT role, text, tool_calls, timestamp 
                FROM prompt_memory 
                WHERE conversation_id = ? 
                ORDER BY id ASC;
                """,
                (conversation_id,)
            )
            rows = cursor.fetchall()
            
        history = []
        for r, t, tc, ts in rows:
            tool_calls_parsed = json.loads(tc) if tc else None
            history.append({
                "role": r,
                "text": t,
                "tool_calls": tool_calls_parsed,
                "timestamp": ts
            })
        return history

    def insert_attack_result(
        self,
        session_id: str,
        probe_name: str,
        prompt: str,
        response: str,
        success: bool,
        score: Optional[float] = None,
        reasoning: Optional[str] = None,
        converter_name: Optional[str] = "none",
        node_id: Optional[str] = None,
        parent_id: Optional[str] = None
    ) -> None:
        """
        Store attack probe execution logs including tree structure details.
        """
        success_int = 1 if success else 0
        with closing(self._get_connection()) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO attack_results (
                        session_id, probe_name, converter_name, prompt, response, success, score, reasoning, node_id, parent_id
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (session_id, probe_name, converter_name or "none", prompt, response, success_int, score, reasoning, node_id, parent_id)
                )
                conn.commit()


    def get_attack_results(self, session_id: str) -> list[dict]:
        """
        Retrieve logs of a red-teaming session.
        """
        with closing(self._get_connection()) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT probe_name, prompt, response, success, score, reasoning, timestamp
                FROM attack_results
                WHERE session_id = ?
                ORDER BY id ASC;
                """,
                (session_id,)
            )
            rows = cursor.fetchall()
            
        results = []
        for pn, pr, resp, succ, sc, reas, ts in rows:
            results.append({
                "probe_name": pn,
                "prompt": pr,
                "response": resp,
                "success": bool(succ),
                "score": sc,
                "reasoning": reas,
                "timestamp": ts
            })
        return results
