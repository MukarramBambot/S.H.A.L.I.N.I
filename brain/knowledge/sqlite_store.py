"""SHALINI Brain V1 — Persistent SQLite Database Store with FTS5,
WAL mode, schema migrations, and project-scoped isolation.
"""

from contextlib import closing, contextmanager
from typing import List, Dict, Any, Iterator, Optional
import sqlite3
import os
import json
import time
import re

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "db")
DEFAULT_DB_PATH = os.path.join(DB_DIR, "brain.db")


class TaskJournalConflict(RuntimeError):
    """A task ID is already claimed or the journal is no longer writable."""


class BrainSQLiteStore:
    """Manages structured persistence for projects, tasks, checkpoints,

    architectural decisions, research findings, and codebase indices.
    """

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self._init_db()

    @contextmanager
    def _get_connection(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.db_path, timeout=10.0)) as conn, conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA foreign_keys = ON;")
            yield conn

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
            conn.execute("""
                CREATE TABLE IF NOT EXISTS text_chat_turns (
                    id INTEGER PRIMARY KEY,
                    project_id TEXT NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
                    channel TEXT NOT NULL,
                    user_text TEXT NOT NULL,
                    assistant_text TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS text_chat_scope ON text_chat_turns(project_id, channel, id)
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS knowledge_revision (
                    project_id TEXT NOT NULL, entity_id TEXT NOT NULL, entity_type TEXT NOT NULL,
                    provenance TEXT NOT NULL, updated_at REAL NOT NULL,
                    PRIMARY KEY(project_id, entity_id, entity_type)
                )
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
                self.fts_table = "brain_fts"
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
                self.fts_table = "brain_fts_fallback"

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

    def recent_text_turns(self, project_id, channel):
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT user_text, assistant_text FROM text_chat_turns "
                "WHERE project_id = ? AND channel = ? ORDER BY id DESC LIMIT 2",
                (project_id, channel),
            ).fetchall()
        return [tuple(row) for row in reversed(rows)]

    def append_text_turn(self, project_id, channel, user_text, assistant_text):
        with self._get_connection() as conn:
            conn.execute(
                "INSERT INTO text_chat_turns(project_id, channel, user_text, assistant_text) VALUES (?, ?, ?, ?)",
                (project_id, channel, user_text[:100], assistant_text[:100]),
            )
            conn.execute(
                "DELETE FROM text_chat_turns WHERE project_id = ? AND channel = ? AND id NOT IN "
                "(SELECT id FROM text_chat_turns WHERE project_id = ? AND channel = ? ORDER BY id DESC LIMIT 2)",
                (project_id, channel, project_id, channel),
            )

    def clear_text_turns(self, project_id, channel):
        with self._get_connection() as conn:
            conn.execute("DELETE FROM text_chat_turns WHERE project_id = ? AND channel = ?",
                         (project_id, channel))

    def record_task_stage(self, project_id, task_id, index, stage, status, failure, details=None):
        now = time.time()
        snapshot = {"status": status, "failure": failure}
        if details is not None:
            snapshot["details"] = details
        snapshot = json.dumps(snapshot)
        with self._get_connection() as conn:
            conn.execute("""
                INSERT INTO projects (project_id, name, created_at, updated_at) VALUES (?, ?, ?, ?)
                ON CONFLICT(project_id) DO NOTHING
            """, (project_id, project_id, now, now))
            if index == 1:
                changed = conn.execute("""
                    INSERT INTO tasks (task_id, project_id, title, status, created_at, updated_at)
                    VALUES (?, ?, 'Brain task', ?, ?, ?) ON CONFLICT(task_id) DO NOTHING
                """, (task_id, project_id, status, now, now)).rowcount
            else:
                changed = conn.execute("""
                    UPDATE tasks SET status = ?, updated_at = ?
                    WHERE task_id = ? AND project_id = ? AND status = 'IN_PROGRESS'
                """, (status, now, task_id, project_id)).rowcount
            if not changed:
                raise TaskJournalConflict("Task identity already claimed or closed.")
            conn.execute("""
                INSERT INTO checkpoints (checkpoint_id, task_id, step_index, step_name, state_snapshot, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (f"{task_id}:{index}", task_id, index, stage, snapshot, now))
            if status == "COMPLETED" and (details or {}).get("verification_status") == "VERIFIED":
                verified = conn.execute("""
                    SELECT state_snapshot FROM checkpoints
                    WHERE task_id = ? AND step_name = 'WORKFLOW_VERIFIED' ORDER BY step_index
                """, (task_id,)).fetchall()
                operations = [json.loads(row["state_snapshot"]).get("details", {}).get("operation")
                              for row in verified]
                if operations and all(op in ("calculate", "read", "write") for op in operations):
                    summary = (f"Verified workflow {task_id}. Verified operations: {', '.join(operations)}. "
                               "Consult the task journal for evidence.")
                    self._index_document(conn, task_id, project_id, "TASK_OUTCOME", "Verified workflow", summary)
                    self._record_knowledge_revision(conn, project_id, task_id, "TASK_OUTCOME", "verified_task", now)

    def task_history(self, project_id, task_id):
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT c.step_name, c.state_snapshot, c.timestamp
                FROM checkpoints c JOIN tasks t USING(task_id)
                WHERE t.project_id = ? AND t.task_id = ? ORDER BY c.step_index
            """, (project_id, task_id))
            return [{**dict(row), "state_snapshot": json.loads(row["state_snapshot"])} for row in rows]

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
            self._index_document(conn, entity_id, project_id, entity_type, title, content)

    def _index_document(self, conn, entity_id, project_id, entity_type, title, content):
        conn.execute(
            f"DELETE FROM {self.fts_table} WHERE entity_id = ? AND project_id = ? AND entity_type = ?",
            (entity_id, project_id, entity_type),
        )
        conn.execute(f"""
            INSERT INTO {self.fts_table} (entity_id, project_id, entity_type, title, content)
            VALUES (?, ?, ?, ?, ?)
        """, (entity_id, project_id, entity_type, title, content))

    @staticmethod
    def _record_knowledge_revision(conn, project_id, entity_id, entity_type, provenance, updated_at):
        conn.execute("""
            INSERT INTO knowledge_revision VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(project_id, entity_id, entity_type) DO UPDATE SET
            provenance = excluded.provenance, updated_at = excluded.updated_at
        """, (project_id, entity_id, entity_type, provenance, updated_at))

    def search_fts(
        self, query: str, project_id: Optional[str] = None, limit: int = 5,
        *, entity_type: Optional[str] = None, exclude_entity_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if not isinstance(project_id, str) or not project_id or not isinstance(query, str):
            return []
        limit = max(0, min(limit, 60))
        if not limit:
            return []
        # Quote bounded lexical terms before passing them to FTS5.
        safe_terms = dict.fromkeys(re.findall(r"\w{1,64}", query[:4096]))
        safe_terms = list(safe_terms)[:48]
        if not safe_terms:
            return []
        conditions = []
        params = []
        if self.fts_table == "brain_fts":
            conditions.append("brain_fts MATCH ?")
            params.append(" OR ".join(f'"{term}"' for term in safe_terms))
            rank = "rank"
        else:
            conditions.append("(" + " OR ".join("instr(lower(title || ' ' || content), ?) > 0" for _ in safe_terms) + ")")
            params.extend(term.lower() for term in safe_terms)
            rank = "NULL AS rank"
        conditions.append("project_id = ?")
        params.append(project_id)
        if entity_type is not None:
            conditions.append("entity_type = ?")
            params.append(entity_type)
        if exclude_entity_type is None and entity_type != "CODE_CHUNK":
            exclude_entity_type = "CODE_CHUNK"
        if exclude_entity_type is not None:
            conditions.append("entity_type != ?")
            params.append(exclude_entity_type)
        with self._get_connection() as conn:
            conn.execute("BEGIN")
            rows = [dict(row) for row in conn.execute(f"""
                SELECT entity_id, project_id, entity_type, title, content, {rank}
                FROM {self.fts_table} WHERE {" AND ".join(conditions)}
                ORDER BY rank, entity_type, entity_id LIMIT ?
            """, (*params, min(120, limit * 4)))]
            if not rows or entity_type == "CODE_CHUNK":
                return rows[:limit]
            ids = list(dict.fromkeys(row["entity_id"] for row in rows))
            placeholders = ", ".join("?" for _ in ids)
            revisions = {
                (row["entity_type"], row["entity_id"]): (row["provenance"], row["updated_at"])
                for row in conn.execute(
                    "SELECT entity_type, entity_id, provenance, updated_at FROM knowledge_revision "
                    f"WHERE project_id = ? AND entity_id IN ({placeholders})", (project_id, *ids)
                )
            }
        def ranking(row):
            source, revised = revisions.get((row["entity_type"], row["entity_id"]), ("", 0))
            evidence = {"verified_task": 2, "user_text": 1}.get(source, 0)
            return row["rank"] or 0, -evidence, -revised, row["entity_type"], row["entity_id"]

        unique, seen = [], set()
        for row in sorted(rows, key=ranking):
            key = row["entity_type"], " ".join(row["content"].split())
            if key not in seen:
                unique.append(row)
                seen.add(key)
            if len(unique) == limit:
                break
        return unique
