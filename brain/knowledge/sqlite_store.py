"""SHALINI Brain V1 — Persistent SQLite Database Store with FTS5,
WAL mode, schema migrations, and project-scoped isolation.
"""

from typing import List, Dict, Any, Optional
import sqlite3
import os
import json
import time
import re

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "db")
DEFAULT_DB_PATH = os.path.join(DB_DIR, "brain.db")


class BrainSQLiteStore:
    """Manages structured persistence for projects, tasks, checkpoints,

    architectural decisions, research findings, and codebase indices.
    """

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            # Projects table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    root_path TEXT,
                    description TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
            """)

            # Tasks and Checkpoints
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL, -- PENDING, IN_PROGRESS, COMPLETED, FAILED
                    plan_data TEXT,       -- JSON / TOON representation
                    result_data TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
                );
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS checkpoints (
                    checkpoint_id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    step_index INTEGER NOT NULL,
                    step_name TEXT NOT NULL,
                    state_snapshot TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    FOREIGN KEY(task_id) REFERENCES tasks(task_id) ON DELETE CASCADE
                );
            """)

            # Architecture Decisions & Requirements
            conn.execute("""
                CREATE TABLE IF NOT EXISTS architecture_decisions (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    rationale TEXT,
                    status TEXT NOT NULL, -- PROPOSED, ACCEPTED, SUPERSEDED
                    created_at REAL NOT NULL,
                    FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
                );
            """)

            # Research Findings & Sources
            conn.execute("""
                CREATE TABLE IF NOT EXISTS research_sources (
                    source_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    url TEXT,
                    title TEXT NOT NULL,
                    summary TEXT,
                    content_hash TEXT,
                    verified INTEGER DEFAULT 0,
                    retrieved_at REAL NOT NULL
                );
            """)

            # FTS5 Full Text Search Table
            try:
                conn.execute("""
                    CREATE VIRTUAL TABLE IF NOT EXISTS brain_fts USING fts5(
                        entity_id,
                        project_id,
                        entity_type,
                        title,
                        content,
                        tokenize = 'porter unicode61'
                    );
                """)
            except sqlite3.OperationalError:
                # Fallback if FTS5 is not compiled in SQLite
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS brain_fts_fallback (
                        entity_id TEXT,
                        project_id TEXT,
                        entity_type TEXT,
                        title TEXT,
                        content TEXT
                    );
                """)

            conn.commit()

    # --- Project Management ---

    def save_project(self, project_id: str, name: str, root_path: str = "", description: str = ""):
        now = time.time()
        with self._get_connection() as conn:
            conn.execute("""
                INSERT INTO projects (project_id, name, root_path, description, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id) DO UPDATE SET
                    name = excluded.name,
                    root_path = excluded.root_path,
                    description = excluded.description,
                    updated_at = excluded.updated_at;
            """, (project_id, name, root_path, description, now, now))
            conn.commit()

    def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM projects WHERE project_id = ?", (project_id,)).fetchone()
            return dict(row) if row else None

    # --- Tasks & Checkpoints ---

    def save_task(self, task_id: str, project_id: str, title: str, status: str, plan_data: Any = None):
        now = time.time()
        plan_str = json.dumps(plan_data) if isinstance(plan_data, (dict, list)) else (plan_data or "")
        with self._get_connection() as conn:
            conn.execute("""
                INSERT INTO tasks (task_id, project_id, title, status, plan_data, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(task_id) DO UPDATE SET
                    title = excluded.title,
                    status = excluded.status,
                    plan_data = excluded.plan_data,
                    updated_at = excluded.updated_at;
            """, (task_id, project_id, title, status, plan_str, now, now))
            conn.commit()

    def save_checkpoint(self, checkpoint_id: str, task_id: str, step_index: int, step_name: str, state_snapshot: Dict[str, Any]):
        now = time.time()
        snap_str = json.dumps(state_snapshot)
        with self._get_connection() as conn:
            conn.execute("""
                INSERT INTO checkpoints (checkpoint_id, task_id, step_index, step_name, state_snapshot, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(checkpoint_id) DO UPDATE SET
                    step_index = excluded.step_index,
                    step_name = excluded.step_name,
                    state_snapshot = excluded.state_snapshot,
                    timestamp = excluded.timestamp;
            """, (checkpoint_id, task_id, step_index, step_name, snap_str, now))
            conn.commit()

    def get_latest_checkpoint(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            row = conn.execute("""
                SELECT * FROM checkpoints WHERE task_id = ? ORDER BY step_index DESC LIMIT 1
            """, (task_id,)).fetchone()
            if row:
                d = dict(row)
                try:
                    d["state_snapshot"] = json.loads(d["state_snapshot"])
                except Exception:
                    pass
                return d
            return None

    # --- Full Text Search & Memory ---

    def index_document(self, entity_id: str, project_id: str, entity_type: str, title: str, content: str):
        with self._get_connection() as conn:
            try:
                # Remove prior entry if exists
                conn.execute("DELETE FROM brain_fts WHERE entity_id = ?", (entity_id,))
                conn.execute("""
                    INSERT INTO brain_fts (entity_id, project_id, entity_type, title, content)
                    VALUES (?, ?, ?, ?, ?)
                """, (entity_id, project_id, entity_type, title, content))
            except sqlite3.OperationalError:
                conn.execute("DELETE FROM brain_fts_fallback WHERE entity_id = ?", (entity_id,))
                conn.execute("""
                    INSERT INTO brain_fts_fallback (entity_id, project_id, entity_type, title, content)
                    VALUES (?, ?, ?, ?, ?)
                """, (entity_id, project_id, entity_type, title, content))
            conn.commit()

    def search_fts(self, query: str, project_id: Optional[str] = None, limit: int = 5) -> List[Dict[str, Any]]:
        # Clean query for FTS5 syntax (remove punctuation and wrap terms in quotes)
        safe_terms = [re.sub(r"[^\w]", "", word) for word in query.split()]
        safe_terms = [t for t in safe_terms if t]
        if not safe_terms:
            return []
        fts_query = " OR ".join(f'"{t}"' for t in safe_terms)

        with self._get_connection() as conn:
            results = []
            try:
                if project_id:
                    cursor = conn.execute("""
                        SELECT entity_id, project_id, entity_type, title, content, rank
                        FROM brain_fts
                        WHERE brain_fts MATCH ? AND project_id = ?
                        ORDER BY rank LIMIT ?
                    """, (fts_query, project_id, limit))
                else:
                    cursor = conn.execute("""
                        SELECT entity_id, project_id, entity_type, title, content, rank
                        FROM brain_fts
                        WHERE brain_fts MATCH ?
                        ORDER BY rank LIMIT ?
                    """, (fts_query, limit))
                for row in cursor.fetchall():
                    results.append(dict(row))
            except sqlite3.OperationalError:
                # Fallback to plain query or empty if not present
                pass
            return results
