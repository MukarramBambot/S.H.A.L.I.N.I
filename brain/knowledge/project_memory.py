"""SHALINI Brain V1 — Project Memory & Context Builder.
Constructs compact TOON/JSON context representations within bounded token budgets.
"""

from typing import List, Dict, Any, Optional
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
            conn.execute("""
                INSERT INTO architecture_decisions (id, project_id, title, decision, rationale, status, created_at)
                VALUES (?, ?, ?, ?, ?, 'ACCEPTED', ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    decision = excluded.decision,
                    rationale = excluded.rationale;
            """, (adr_id, self.project_id, title, decision, rationale, 0.0))
            conn.commit()
        # Index into FTS
        self.store.index_document(
            entity_id=adr_id,
            project_id=self.project_id,
            entity_type="ADR",
            title=title,
            content=f"{decision}\n{rationale}"
        )

    def search_context(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        return self.store.search_fts(query=query, project_id=self.project_id, limit=limit)

    def build_toon_context(self, relevant_query: Optional[str] = None, max_items: int = 5) -> str:
        """Assembles project metadata and relevant facts encoded into TOON format."""
        proj = self.store.get_project(self.project_id) or {"project_id": self.project_id, "name": "Active Project"}
        
        items = []
        if relevant_query:
            results = self.search_context(relevant_query, limit=max_items)
            for r in results:
                items.append({
                    "id": r["entity_id"],
                    "type": r["entity_type"],
                    "title": r["title"],
                    "summary": r["content"][:200]
                })

        context_obj = {
            "project": proj.get("name"),
            "id": self.project_id,
            "relevant_knowledge": items
        }
        return TOONCodec.encode(context_obj)
