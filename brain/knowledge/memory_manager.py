"""Typed, project-scoped records stored in the existing Brain database."""

from dataclasses import asdict, dataclass
import json
from time import time
from typing import Literal
from uuid import uuid4

from .sqlite_store import BrainSQLiteStore


Category = Literal["episodic", "semantic", "procedural"]


@dataclass(frozen=True)
class MemoryRecord:
    memory_id: str
    project_id: str
    category: Category
    title: str
    content: str
    source: str
    timestamp: float
    verified: bool = False
    task_id: str | None = None
    schema_version: int = 1


class MemoryManager:
    def __init__(self, store: BrainSQLiteStore, project_id: str):
        self.store = store
        self.project_id = project_id
        with store._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memory_records (
                    project_id TEXT NOT NULL,
                    memory_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (project_id, memory_id)
                )
            """)

    def _validate(self, record):
        if record.project_id != self.project_id or type(record.schema_version) is not int or record.schema_version != 1:
            raise ValueError("Memory project or schema version does not match.")
        if record.category not in ("episodic", "semantic", "procedural") or type(record.verified) is not bool:
            raise ValueError("Invalid memory category or verification status.")
        if not all(isinstance(value, str) and value.strip() for value in (
            record.memory_id, record.title, record.content, record.source,
        )):
            raise ValueError("Memory ID, title, content and provenance are required.")
        if len(record.content) > 16000 or any(len(value) > 256 for value in (
            record.title, record.source, record.memory_id,
        )):
            raise ValueError("Memory record exceeds its size budget.")
        if record.task_id is not None and (not isinstance(record.task_id, str) or len(record.task_id) > 256):
            raise ValueError("Invalid related task ID.")
        if type(record.timestamp) not in (float, int) or not 0 < record.timestamp < 1e12:
            raise ValueError("Invalid memory timestamp.")

    def _write(self, conn, record, *, replace=True):
        conflict = "DO UPDATE SET payload = excluded.payload" if replace else "DO NOTHING"
        result = conn.execute(f"""
            INSERT INTO memory_records VALUES (?, ?, ?)
            ON CONFLICT(project_id, memory_id) {conflict}
        """, (self.project_id, record.memory_id, json.dumps(asdict(record), ensure_ascii=False)))
        if not result.rowcount:
            raise ValueError("Import would overwrite an existing record.")
        if record.verified:
            self.store._index_document(conn, record.memory_id, self.project_id, "MEMORY_RECORD", record.title, record.content)
        else:
            self._delete_index(conn, record.memory_id)

    def _delete_index(self, conn, memory_id):
        conn.execute(f"""
            DELETE FROM {self.store.fts_table} WHERE project_id = ? AND entity_id = ? AND entity_type = 'MEMORY_RECORD'
        """, (self.project_id, memory_id))

    def save(self, category: Category, title: str, content: str, source: str, *, verified=False, task_id=None):
        record = MemoryRecord(uuid4().hex, self.project_id, category, title, content, source, time(), verified, task_id)
        self.put(record)
        return record

    def put(self, record: MemoryRecord):
        self._validate(record)
        with self.store._get_connection() as conn:
            self._write(conn, record)

    def get(self, memory_id: str):
        with self.store._get_connection() as conn:
            row = conn.execute("SELECT payload FROM memory_records WHERE project_id = ? AND memory_id = ?",
                               (self.project_id, memory_id)).fetchone()
        return MemoryRecord(**json.loads(row["payload"])) if row is not None else None

    def search(self, query: str, limit=5):
        return self.store.search_fts(query, self.project_id, max(1, min(limit, 20)), entity_type="MEMORY_RECORD")

    def delete(self, memory_id: str):
        with self.store._get_connection() as conn:
            deleted = conn.execute("DELETE FROM memory_records WHERE project_id = ? AND memory_id = ?",
                                   (self.project_id, memory_id)).rowcount
            self._delete_index(conn, memory_id)
        return bool(deleted)

    def export_json(self):
        with self.store._get_connection() as conn:
            rows = conn.execute("SELECT payload FROM memory_records WHERE project_id = ? ORDER BY memory_id", (self.project_id,))
            return json.dumps([json.loads(row["payload"]) for row in rows], ensure_ascii=False)

    def import_json(self, content: str):
        if len(content) > 2_000_000:
            raise ValueError("Memory import exceeds its size budget.")
        data = json.loads(content)
        if not isinstance(data, list) or len(data) > 1000 or not all(isinstance(item, dict) for item in data):
            raise ValueError("Expected a JSON array of at most 1000 records.")
        try:
            records = [MemoryRecord(**item) for item in data]
        except TypeError as exc:
            raise ValueError("Invalid memory record fields.") from exc
        for record in records:
            self._validate(record)
        if len({record.memory_id for record in records}) != len(records):
            raise ValueError("Duplicate memory IDs in import.")
        with self.store._get_connection() as conn:
            for record in records:
                self._write(conn, record, replace=False)
        return len(records)

    def rebuild_cache(self):
        with self.store._get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(f"DELETE FROM {self.store.fts_table} WHERE project_id = ? AND entity_type = 'MEMORY_RECORD'",
                         (self.project_id,))
            for row in conn.execute("SELECT payload FROM memory_records WHERE project_id = ?", (self.project_id,)):
                record = MemoryRecord(**json.loads(row["payload"]))
                self._validate(record)
                if record.verified:
                    self.store._index_document(conn, record.memory_id, self.project_id, "MEMORY_RECORD", record.title, record.content)
