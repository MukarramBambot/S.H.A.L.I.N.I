"""Typed lifecycle and bounded persistent claims using the existing SQLite store."""

from collections import deque
from dataclasses import dataclass
from enum import Enum
from math import isfinite
from threading import RLock
from types import MappingProxyType
from typing import Mapping

from .api import BrainRequest, BrainResponse, Clock, ContractError, RequestMetadata
from brain.knowledge.sqlite_store import BrainSQLiteStore


class RequestState(str, Enum):
    RECEIVED = "RECEIVED"
    VALIDATED = "VALIDATED"
    CONTEXT_READY = "CONTEXT_READY"
    GENERATING = "GENERATING"
    AWAITING_CONSENT = "AWAITING_CONSENT"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


TERMINAL = frozenset({RequestState.COMPLETED, RequestState.CANCELLED, RequestState.FAILED})
_EDGES = {
    RequestState.RECEIVED: {RequestState.VALIDATED},
    RequestState.VALIDATED: {RequestState.CONTEXT_READY},
    RequestState.CONTEXT_READY: {RequestState.GENERATING, RequestState.EXECUTING, RequestState.VERIFYING, RequestState.COMPLETED},
    RequestState.GENERATING: {RequestState.AWAITING_CONSENT, RequestState.EXECUTING, RequestState.VERIFYING},
    RequestState.AWAITING_CONSENT: {RequestState.EXECUTING},
    RequestState.EXECUTING: {RequestState.AWAITING_CONSENT, RequestState.VERIFYING},
    RequestState.VERIFYING: {RequestState.AWAITING_CONSENT, RequestState.EXECUTING, RequestState.COMPLETED},
}


@dataclass(frozen=True)
class StateRecord:
    metadata: RequestMetadata
    state: RequestState
    timestamp: float


class RequestLifecycle:
    def __init__(self, metadata: RequestMetadata, clock: Clock, history_limit: int = 32):
        if type(history_limit) is not int or not 1 <= history_limit <= 256:
            raise ContractError("invalid_history_limit")
        self.metadata, self.clock = metadata, clock
        self.lock = RLock()
        self._state = RequestState.RECEIVED
        self._history = deque([StateRecord(metadata, self._state, clock.now())], maxlen=history_limit)

    @property
    def state(self) -> RequestState:
        with self.lock:
            return self._state

    @property
    def history(self) -> tuple[StateRecord, ...]:
        with self.lock:
            return tuple(self._history)

    def transition(self, target: RequestState) -> None:
        with self.lock:
            if type(target) is not RequestState or self._state in TERMINAL or (
                    target not in _EDGES.get(self._state, set()) and target not in {RequestState.CANCELLED, RequestState.FAILED}):
                raise ContractError("invalid_state_transition")
            self._state = target
            self._history.append(StateRecord(self.metadata, target, self.clock.now()))


class EventType(str, Enum):
    REQUEST_STARTED = "REQUEST_STARTED"
    CONTEXT_READY = "CONTEXT_READY"
    GENERATION_STARTED = "GENERATION_STARTED"
    TOKEN = "TOKEN"
    TOOL_PROPOSED = "TOOL_PROPOSED"
    AUTHORIZATION_REQUIRED = "AUTHORIZATION_REQUIRED"
    TOOL_STARTED = "TOOL_STARTED"
    TOOL_COMPLETED = "TOOL_COMPLETED"
    VERIFICATION_STARTED = "VERIFICATION_STARTED"
    REQUEST_COMPLETED = "REQUEST_COMPLETED"
    REQUEST_CANCELLED = "REQUEST_CANCELLED"
    REQUEST_FAILED = "REQUEST_FAILED"


TERMINAL_EVENTS = frozenset({EventType.REQUEST_COMPLETED, EventType.REQUEST_CANCELLED, EventType.REQUEST_FAILED})
_PAYLOAD = {
    EventType.REQUEST_STARTED: {"route": str},
    EventType.CONTEXT_READY: {"records": int, "delegated": bool},
    EventType.GENERATION_STARTED: {"backend": str},
    EventType.TOKEN: {"text": str},
    EventType.TOOL_PROPOSED: {"tool": str, "step": int},
    EventType.AUTHORIZATION_REQUIRED: {"tool": str, "step": int},
    EventType.TOOL_STARTED: {"tool": str, "step": int},
    EventType.TOOL_COMPLETED: {"status": str, "step": int},
    EventType.VERIFICATION_STARTED: {"step": int},
    EventType.REQUEST_COMPLETED: {"effect": str, "output_chars": int},
    EventType.REQUEST_CANCELLED: {"code": str, "effect": str, "output_chars": int},
    EventType.REQUEST_FAILED: {"code": str, "effect": str, "output_chars": int},
}


@dataclass(frozen=True)
class LifecycleEvent:
    metadata: RequestMetadata
    sequence: int
    timestamp: float
    event_type: EventType
    payload: Mapping[str, object]
    schema_version: str = "shalini.lifecycle/1"

    def __post_init__(self):
        if (type(self.metadata) is not RequestMetadata or type(self.sequence) is not int or self.sequence < 0
                or type(self.timestamp) not in (int, float) or not isfinite(self.timestamp)
                or type(self.event_type) is not EventType or self.schema_version != "shalini.lifecycle/1"):
            raise ContractError("invalid_lifecycle_event")
        schema = _PAYLOAD[self.event_type]
        if set(self.payload) != set(schema) or any(type(self.payload[k]) is not t for k, t in schema.items()):
            raise ContractError("invalid_event_payload")
        if any(isinstance(v, str) and len(v) > 4096 for v in self.payload.values()):
            raise ContractError("event_payload_limit")
        object.__setattr__(self, "payload", MappingProxyType(dict(self.payload)))

    @property
    def request_id(self) -> str:
        return self.metadata.request_id


@dataclass(frozen=True)
class LifecycleLimits:
    active_requests: int = 2
    pending_requests: int = 16
    model_generations: int = 1
    tool_operations: int = 1
    tool_steps: int = 4
    duration_seconds: float = 120
    buffered_events: int = 64
    context_tokens: int = 1024
    retained_requests: int = 128
    history_records: int = 32
    output_chars: int = 32768

    def __post_init__(self):
        for name, lo, hi in [("active_requests", 1, 8), ("pending_requests", 1, 1024),
                             ("tool_steps", 1, 8), ("buffered_events", 4, 256),
                             ("context_tokens", 2, 65536), ("retained_requests", 1, 10000),
                             ("history_records", 1, 256), ("output_chars", 1, 1048576)]:
            value = getattr(self, name)
            if type(value) is not int or not lo <= value <= hi:
                raise ContractError("invalid_lifecycle_limits")
        if (any(type(v) is not int or not 1 <= v <= self.active_requests for v in (self.model_generations, self.tool_operations))
                or type(self.duration_seconds) not in (float, int) or not 0 < self.duration_seconds <= 300):
            raise ContractError("invalid_lifecycle_limits")


@dataclass(frozen=True)
class LifecycleOutcome:
    response: BrainResponse
    state: RequestState
    verified_effects: int = 0
    uncertain_effect: bool = False


class SQLiteRequestClaims:
    """Bounded claim ledger in the existing authoritative DB, never a replay queue."""

    def __init__(self, store: BrainSQLiteStore, capacity: int = 128):
        if type(capacity) is not int or not 1 <= capacity <= 10000:
            raise ContractError("invalid_claim_capacity")
        self.store, self.capacity = store, capacity
        with store._get_connection() as conn:
            conn.execute("PRAGMA busy_timeout=50")
            conn.execute("""CREATE TABLE IF NOT EXISTS v4_request_claims (
                request_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, session_id TEXT NOT NULL,
                user_id TEXT NOT NULL, trace_id TEXT NOT NULL, terminal TEXT,
                verified_effects INTEGER NOT NULL DEFAULT 0, uncertain_effect INTEGER NOT NULL DEFAULT 0)""")

    def claim(self, request: BrainRequest) -> None:
        m = request.metadata
        with self.store._get_connection() as conn:
            conn.execute("PRAGMA busy_timeout=50")
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT 1 FROM v4_request_claims WHERE request_id=?", (m.request_id,)).fetchone():
                raise ContractError("duplicate_request")
            if conn.execute("SELECT count(*) FROM v4_request_claims").fetchone()[0] >= self.capacity:
                raise ContractError("claim_capacity")
            conn.execute("INSERT INTO v4_request_claims(request_id,project_id,session_id,user_id,trace_id) VALUES(?,?,?,?,?)",
                         (m.request_id, m.project_id, m.session_id, m.user_id, m.trace_id))

    def finish(self, request: BrainRequest, outcome: LifecycleOutcome) -> None:
        m = request.metadata
        with self.store._get_connection() as conn:
            conn.execute("PRAGMA busy_timeout=50")
            cursor = conn.execute("""UPDATE v4_request_claims SET terminal=?,verified_effects=?,uncertain_effect=?
                WHERE request_id=? AND project_id=? AND user_id=? AND terminal IS NULL""",
                                  (outcome.state.value, outcome.verified_effects, int(outcome.uncertain_effect),
                                   m.request_id, m.project_id, m.user_id))
            if cursor.rowcount != 1:
                raise ContractError("claim_conflict")

    def inspect(self, request_id: str, project_id: str, user_id: str) -> dict | None:
        with self.store._get_connection() as conn:
            conn.execute("PRAGMA busy_timeout=50")
            row = conn.execute("SELECT * FROM v4_request_claims WHERE request_id=? AND project_id=? AND user_id=?",
                               (request_id, project_id, user_id)).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["recovery"] = "inspect_only" if row["terminal"] is None else "terminal_no_replay"
        result["reconciliation_required"] = row["terminal"] is None or bool(row["uncertain_effect"])
        return result
