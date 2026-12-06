"""Persistent scoped structured knowledge and verified experience storage on SQLite."""
from dataclasses import dataclass
import json
import time
from typing import Any, Callable, List, Optional, Tuple
from uuid import uuid4

from brain.cognition.symbolic_engine import Fact
from brain.contracts.api import ContractError
from brain.knowledge.sqlite_store import BrainSQLiteStore


@dataclass(frozen=True)
class KnowledgeFact:
    fact_id: str
    project_id: str
    owner_id: str
    entity_id: str
    relation: str
    value: Any
    confidence: float
    verification_status: str  # verified | unverified
    revision: int
    source_ref: str
    expires_at: Optional[float]


@dataclass(frozen=True)
class VerifiedExperience:
    exp_id: str
    project_id: str
    owner_id: str
    goal: str
    skill_id: str
    status: str  # verified | failed
    result: Any
    preconditions: Tuple[str, ...]
    limitations: str
    evidence_ref: str
    requires_authorization: bool = True
    auto_replay: bool = False


class KnowledgeGraph:
    """Project- and owner-isolated structured knowledge and experience store."""

    def __init__(self, store: BrainSQLiteStore, project_id: str, owner_id: str, *, wall: Callable[[], float] = time.time):
        if not project_id or not owner_id:
            raise ContractError("memory_validation_failed")
        self.store = store
        self.project_id = project_id
        self.owner_id = owner_id
        self.wall = wall
        self._init_tables()

    def _init_tables(self) -> None:
        with self.store._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ib_knowledge_facts (
                    project_id TEXT NOT NULL,
                    owner_id TEXT NOT NULL,
                    fact_id TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    relation TEXT NOT NULL,
                    value_json TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    verification_status TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    source_ref TEXT NOT NULL,
                    expires_at REAL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (project_id, owner_id, fact_id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ib_knowledge_conflicts (
                    conflict_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    owner_id TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    relation TEXT NOT NULL,
                    existing_fact_id TEXT NOT NULL,
                    incoming_value_json TEXT NOT NULL,
                    recorded_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ib_verified_experiences (
                    exp_id TEXT NOT NULL,
                    project_id TEXT NOT NULL,
                    owner_id TEXT NOT NULL,
                    goal TEXT NOT NULL,
                    skill_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    preconditions_json TEXT NOT NULL,
                    limitations TEXT NOT NULL,
                    evidence_ref TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    PRIMARY KEY (project_id, owner_id, exp_id)
                )
                """
            )

    def put_fact(
        self,
        fact_id: str,
        entity_id: str,
        relation: str,
        value: Any,
        *,
        confidence: float = 1.0,
        verification_status: str = "verified",
        expected_revision: int = 0,
        source_ref: str = "",
        ttl_seconds: Optional[float] = None,
    ) -> KnowledgeFact:
        if verification_status not in ("verified", "unverified") or not (0.0 <= confidence <= 1.0):
            raise ContractError("memory_validation_failed")
        now = self.wall()
        expires_at = (now + ttl_seconds) if ttl_seconds is not None else None
        payload = json.dumps(value, sort_keys=True, separators=(",", ":"))

        conflict = False
        with self.store._get_connection() as conn:
            row = conn.execute(
                "SELECT revision FROM ib_knowledge_facts WHERE project_id=? AND owner_id=? AND fact_id=?",
                (self.project_id, self.owner_id, fact_id),
            ).fetchone()
            current_rev = int(row["revision"]) if row else 0
            if current_rev != expected_revision:
                conn.execute(
                    """INSERT INTO ib_knowledge_conflicts
                       (conflict_id, project_id, owner_id, entity_id, relation, existing_fact_id, incoming_value_json, recorded_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (uuid4().hex, self.project_id, self.owner_id, entity_id, relation, fact_id, payload, now),
                )
                conflict = True
            else:
                next_rev = current_rev + 1
                if row is None:
                    conn.execute(
                        """INSERT INTO ib_knowledge_facts
                           (project_id, owner_id, fact_id, entity_id, relation, value_json, confidence,
                            verification_status, revision, source_ref, expires_at, created_at, updated_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            self.project_id, self.owner_id, fact_id, entity_id, relation, payload,
                            confidence, verification_status, next_rev, source_ref, expires_at, now, now,
                        ),
                    )
                else:
                    conn.execute(
                        """UPDATE ib_knowledge_facts
                           SET entity_id=?, relation=?, value_json=?, confidence=?, verification_status=?,
                               revision=?, source_ref=?, expires_at=?, updated_at=?
                           WHERE project_id=? AND owner_id=? AND fact_id=?""",
                        (
                            entity_id, relation, payload, confidence, verification_status,
                            next_rev, source_ref, expires_at, now,
                            self.project_id, self.owner_id, fact_id,
                        ),
                    )
        if conflict:
            raise ContractError("memory_conflict")

        return KnowledgeFact(
            fact_id, self.project_id, self.owner_id, entity_id, relation,
            value, confidence, verification_status, next_rev, source_ref, expires_at,
        )

    def query_facts(self, *, entity_id: Optional[str] = None, relation: Optional[str] = None) -> List[KnowledgeFact]:
        now = self.wall()
        sql = """SELECT fact_id, entity_id, relation, value_json, confidence, verification_status,
                        revision, source_ref, expires_at
                 FROM ib_knowledge_facts
                 WHERE project_id=? AND owner_id=? AND (expires_at IS NULL OR expires_at > ?)"""
        params: List[Any] = [self.project_id, self.owner_id, now]
        if entity_id is not None:
            sql += " AND entity_id=?"
            params.append(entity_id)
        if relation is not None:
            sql += " AND relation=?"
            params.append(relation)
        sql += " ORDER BY fact_id"

        with self.store._get_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            KnowledgeFact(
                r["fact_id"], self.project_id, self.owner_id, r["entity_id"], r["relation"],
                json.loads(r["value_json"]), float(r["confidence"]), r["verification_status"],
                int(r["revision"]), r["source_ref"], r["expires_at"],
            )
            for r in rows
        ]

    def conflicts(self) -> List[dict]:
        with self.store._get_connection() as conn:
            rows = conn.execute(
                """SELECT conflict_id, entity_id, relation, existing_fact_id, incoming_value_json, recorded_at
                   FROM ib_knowledge_conflicts WHERE project_id=? AND owner_id=? ORDER BY recorded_at""",
                (self.project_id, self.owner_id),
            ).fetchall()
        return [dict(r) for r in rows]

    def to_symbolic_facts(self) -> List[Fact]:
        return [
            Fact(
                fact_id=f.fact_id,
                subject=f.entity_id,
                predicate=f.relation,
                value=f.value,
                trusted=(f.verification_status == "verified"),
                revision=f.revision,
                source_ref=f.source_ref,
            )
            for f in self.query_facts()
        ]

    def record_experience(
        self,
        goal: str,
        skill_id: str,
        status: str,
        result: Any,
        *,
        preconditions: Tuple[str, ...] = (),
        limitations: str = "",
        evidence_ref: str = "",
        exp_id: Optional[str] = None,
    ) -> VerifiedExperience:
        if status not in ("verified", "failed"):
            raise ContractError("memory_validation_failed")
        eid = exp_id or uuid4().hex
        now = self.wall()
        with self.store._get_connection() as conn:
            conn.execute(
                """INSERT INTO ib_verified_experiences
                   (exp_id, project_id, owner_id, goal, skill_id, status, result_json,
                    preconditions_json, limitations, evidence_ref, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    eid, self.project_id, self.owner_id, goal, skill_id, status,
                    json.dumps(result, sort_keys=True, separators=(",", ":")),
                    json.dumps(list(preconditions)),
                    limitations, evidence_ref, now,
                ),
            )
        return VerifiedExperience(
            eid, self.project_id, self.owner_id, goal, skill_id, status,
            result, preconditions, limitations, evidence_ref,
            requires_authorization=True, auto_replay=False,
        )

    def suggest_experience(self, goal: str) -> List[VerifiedExperience]:
        """Advisory only: recalled verified workflows still require current authorization and resource checks."""
        with self.store._get_connection() as conn:
            rows = conn.execute(
                """SELECT exp_id, goal, skill_id, status, result_json, preconditions_json, limitations, evidence_ref
                   FROM ib_verified_experiences
                   WHERE project_id=? AND owner_id=? AND goal=? AND status='verified'
                   ORDER BY created_at DESC LIMIT 5""",
                (self.project_id, self.owner_id, goal),
            ).fetchall()
        return [
            VerifiedExperience(
                r["exp_id"], self.project_id, self.owner_id, r["goal"], r["skill_id"], r["status"],
                json.loads(r["result_json"]), tuple(json.loads(r["preconditions_json"])),
                r["limitations"], r["evidence_ref"],
                requires_authorization=True, auto_replay=False,
            )
            for r in rows
        ]
