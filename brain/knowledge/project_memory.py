"""SHALINI Brain V1 — Project Memory & Context Builder.
Constructs compact TOON/JSON context representations within bounded token budgets.
"""

from typing import List, Dict, Any, Optional
from uuid import NAMESPACE_URL, uuid5
from .sqlite_store import BrainSQLiteStore
from .toon_codec import TOONCodec


class ProjectMemory:
    """Provides high-level project-scoped memory, architecture logging,

    and compact context synthesis using TOON.
    """

    def __init__(self, project_id: str, store: Optional[BrainSQLiteStore] = None):
        self.project_id = project_id
        self.store = store or BrainSQLiteStore()

    def record_decision(self, adr_id: str, title: str, decision: str, rationale: str = ""):
        with self.store._get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            legacy = conn.execute(
                "SELECT project_id FROM architecture_decisions WHERE id = ?", (adr_id,),
            ).fetchone()
            if legacy is not None and legacy["project_id"] != self.project_id:
                adr_id = str(uuid5(NAMESPACE_URL, TOONCodec.encode([self.project_id, adr_id])))
            conn.execute("""
                INSERT INTO architecture_decisions (id, project_id, title, decision, rationale, status, created_at)
                VALUES (?, ?, ?, ?, ?, 'ACCEPTED', ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    decision = excluded.decision,
                    rationale = excluded.rationale
                WHERE architecture_decisions.project_id = excluded.project_id;
            """, (adr_id, self.project_id, title, decision, rationale, 0.0))
            self.store._index_document(conn, adr_id, self.project_id, "ADR", title, f"{decision}\n{rationale}")

    def search_context(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        return self.store.search_fts(query=query, project_id=self.project_id, limit=limit)

    def build_toon_context(self, relevant_query: Optional[str] = None, max_items: int = 5) -> str:
        """Assembles project metadata and relevant facts encoded into TOON format."""
        return TOONCodec.encode(self.context_data(relevant_query, max_items))

    def context_data(self, relevant_query: Optional[str] = None, max_items: int = 5) -> Dict[str, Any]:
        proj = self.store.get_project(self.project_id) or {"project_id": self.project_id, "name": "Active Project"}
        
        items = []
        if relevant_query:
            results = self.store.search_fts(
                relevant_query, project_id=self.project_id, limit=max(0, min(max_items, 10)),
                exclude_entity_type="CODE_CHUNK",
            )
            for r in results:
                items.append({
                    "id": r["entity_id"],
                    "type": r["entity_type"],
                    "title": r["title"],
                    "summary": r["content"][:200]
                })

        return {
            "project": proj.get("name"),
            "id": self.project_id,
            "relevant_knowledge": items
        }
