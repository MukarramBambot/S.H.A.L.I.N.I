"""One SQLite claim owner: legacy tombstones and opt-in finite replay identities.

Admission identities never authorize tools. Keys belong to the trusted database,
not to model prompts, event payloads or external callers.
"""
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, replace
from hashlib import sha256
import hmac
import json
from math import isfinite
import secrets
from time import time
from typing import TYPE_CHECKING
from uuid import uuid4

from .api import BrainRequest, Clock, ContractError, ToolCall
from brain.knowledge.sqlite_store import BrainSQLiteStore

if TYPE_CHECKING:
    from .lifecycle import LifecycleOutcome


@dataclass(frozen=True)
class RequestIdentity:
    issued_at: float
    expires_at: float
    fingerprint: str
    signature: str = field(repr=False)
    version: str = 'shalini.identity/1'


@dataclass(frozen=True)
class IssuedRequest:
    request: BrainRequest
    identity: RequestIdentity


class WallClock:
    def now(self) -> float:
        return time()


def operation_fingerprint(request: BrainRequest, route: str, tools: tuple[ToolCall, ...]) -> str:
    if (type(request) is not BrainRequest or route not in ('core', 'model', 'tools')
            or type(tools) is not tuple or len(tools) > 8 or any(type(t) is not ToolCall for t in tools)):
        raise ContractError('invalid_identity_operation')
    if (route == 'tools') != bool(tools):
        raise ContractError('invalid_identity_operation')
    if (len(request.project_root or '') > 4096 or any(len(t.arguments)>2 for t in tools)
            or sum(len(k)+len(v) for t in tools for k,v in t.arguments.items())>65536):
        raise ContractError('identity_operation_limit')
    data = {'version': 'shalini.operation/1', 'api_version': request.api_version, 'metadata': asdict(request.metadata),
            'content': request.content, 'selection': asdict(request.selection), 'limits': asdict(request.limits),
            'source': request.source, 'project_root': request.project_root,
            'route': route, 'tools': [{'name': t.name, 'arguments': dict(t.arguments)} for t in tools]}
    try:
        encoded = json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    except (ValueError, TypeError, UnicodeError) as exc:
        raise ContractError('invalid_identity_operation') from exc
    if len(encoded) > 100000:
        raise ContractError('identity_operation_limit')
    # Deadline is process-local and must be refreshed/validated at ingress after
    # restart; it cannot extend the independent signed admission validity window.
    return sha256(encoded).hexdigest()


class SQLiteRequestClaims:
    """Same authoritative DB, atomic claims, no replay queue or tool authority.

    validity_seconds=None preserves permanent legacy tombstones. Timed mode is
    persisted and cannot be silently downgraded by another/restarted instance.
    """
    _OLD = {'request_id','project_id','session_id','user_id','trace_id','terminal','verified_effects','uncertain_effect'}
    _NEW = _OLD | {'fingerprint','issued_at','expires_at','error_code'}

    def __init__(self, store: BrainSQLiteStore, capacity: int = 128, *,
                 validity_seconds: int | None = None, wall_clock: Clock | None = None,
                 tombstone_capacity: int = 10000):
        if type(capacity) is not int or not 1 <= capacity <= 10000:
            raise ContractError('invalid_claim_capacity')
        if validity_seconds is not None and (type(validity_seconds) is not int or not 1 <= validity_seconds <= 3600):
            raise ContractError('invalid_identity_window')
        if type(tombstone_capacity) is not int or not 1 <= tombstone_capacity <= 100000:
            raise ContractError('invalid_tombstone_capacity')
        self.store, self.capacity = store, capacity
        self.tombstone_capacity = tombstone_capacity
        self.validity_seconds, self.wall_clock = validity_seconds, wall_clock or WallClock()
        with self._transaction() as conn:
            info = conn.execute('PRAGMA table_info(v4_request_claims)').fetchall()
            if not info and conn.execute("SELECT 1 FROM sqlite_master WHERE name='v4_request_identity'").fetchone():
                raise ContractError('ledger_integrity')
            migrated = False
            if info and {r['name'] for r in info} == self._OLD:
                # Preserve old global identity uniqueness as permanent tombstones.
                conn.execute('ALTER TABLE v4_request_claims RENAME TO v4_request_legacy_claims')
                migrated = True
                info = []
            if info and {r['name'] for r in info} != self._NEW:
                raise ContractError('ledger_integrity')
            if not info:
                conn.execute('''CREATE TABLE v4_request_claims (
                    request_id TEXT NOT NULL, project_id TEXT NOT NULL, session_id TEXT NOT NULL,
                    user_id TEXT NOT NULL, trace_id TEXT NOT NULL,
                    terminal TEXT CHECK(terminal IN ('COMPLETED','CANCELLED','FAILED')),
                    verified_effects INTEGER NOT NULL DEFAULT 0 CHECK(verified_effects>=0),
                    uncertain_effect INTEGER NOT NULL DEFAULT 0 CHECK(uncertain_effect IN (0,1)),
                    fingerprint TEXT, issued_at REAL, expires_at REAL, error_code TEXT,
                    PRIMARY KEY(project_id,user_id,request_id))''')
                if migrated:
                    columns = 'request_id,project_id,session_id,user_id,trace_id,terminal,verified_effects,uncertain_effect'
                    conn.execute(f'INSERT INTO v4_request_claims({columns}) SELECT {columns} FROM v4_request_legacy_claims')
            meta_exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='v4_request_identity'").fetchone()
            if not meta_exists:
                if info:  # Missing signing/policy state on a v2 DB must not reset replay protection.
                    raise ContractError('ledger_integrity')
                conn.execute('''CREATE TABLE v4_request_identity (
                    singleton INTEGER PRIMARY KEY CHECK(singleton=1), version INTEGER NOT NULL,
                    signing_key BLOB NOT NULL, high_water REAL NOT NULL, validity_seconds INTEGER)''')
                conn.execute('INSERT INTO v4_request_identity VALUES(1,2,?,0,?)',
                             (secrets.token_bytes(32), validity_seconds))
            meta = self._meta(conn, allow_enable=True)
            if meta['validity_seconds'] is None and validity_seconds is not None:
                conn.execute('UPDATE v4_request_identity SET validity_seconds=? WHERE singleton=1', (validity_seconds,))
            # Verify the local claim shape/key, not just a matching column list.
            primary = {r['name']: r['pk'] for r in conn.execute('PRAGMA table_info(v4_request_claims)') if r['pk']}
            if primary != {'project_id':1,'user_id':2,'request_id':3}:
                raise ContractError('ledger_integrity')
            # Older code only inserts the original eight columns. Once finite
            # mode is enabled it must fail closed too, rather than bypassing the
            # persisted admission policy after a timed tombstone is pruned.
            conn.execute('''CREATE TRIGGER IF NOT EXISTS v4_claim_identity_required
                BEFORE INSERT ON v4_request_claims
                WHEN (SELECT validity_seconds FROM v4_request_identity WHERE singleton=1) IS NOT NULL
                  AND (NEW.fingerprint IS NULL OR NEW.issued_at IS NULL OR NEW.expires_at IS NULL)
                BEGIN SELECT RAISE(ABORT,'finite_identity_required'); END''')
            conn.execute('''CREATE TABLE IF NOT EXISTS v4_request_tombstones (
                project_id TEXT NOT NULL,user_id TEXT NOT NULL,request_id TEXT NOT NULL,
                payload TEXT NOT NULL,digest TEXT NOT NULL,
                PRIMARY KEY(project_id,user_id,request_id))''')
            conn.execute('''CREATE TABLE IF NOT EXISTS v4_request_execution (
                project_id TEXT NOT NULL,user_id TEXT NOT NULL,request_id TEXT NOT NULL,
                step INTEGER NOT NULL CHECK(step BETWEEN 1 AND 8),tool TEXT NOT NULL,
                intent_at REAL NOT NULL,start_at REAL,outcome_at REAL,
                reconciliation TEXT NOT NULL CHECK(reconciliation IN ('INTENT','STARTED','COMMITTED','UNCERTAIN')),
                PRIMARY KEY(project_id,user_id,request_id,step))''')
            if 'operation_fingerprint' not in {r['name'] for r in conn.execute('PRAGMA table_info(v4_request_execution)')}:
                conn.execute('ALTER TABLE v4_request_execution ADD COLUMN operation_fingerprint TEXT')
            conn.execute('''CREATE TRIGGER IF NOT EXISTS v4_claim_tombstone_guard
                BEFORE INSERT ON v4_request_claims WHEN EXISTS(
                    SELECT 1 FROM v4_request_tombstones WHERE project_id=NEW.project_id
                    AND user_id=NEW.user_id AND request_id=NEW.request_id)
                BEGIN SELECT RAISE(ABORT,'duplicate_request'); END''')
            if conn.execute("SELECT 1 FROM sqlite_master WHERE name='v4_request_legacy_claims'").fetchone():
                conn.execute('''CREATE TRIGGER IF NOT EXISTS v4_claim_legacy_global_guard
                    BEFORE INSERT ON v4_request_claims WHEN EXISTS(
                    SELECT 1 FROM v4_request_legacy_claims WHERE request_id=NEW.request_id)
                    BEGIN SELECT RAISE(ABORT,'duplicate_request'); END''')

    @contextmanager
    def _transaction(self):
        with self.store._get_connection() as conn:
            conn.execute('PRAGMA busy_timeout=50')
            conn.execute('BEGIN IMMEDIATE')
            try:
                yield conn
            except ContractError as exc:
                # A caller can be suspended between the durable clock sample
                # and claim validation. Preserve a later observed expiry even
                # though the rejected claim itself must roll back.
                observed=getattr(exc,'observed_expiry_time',None)
                if observed is not None:
                    conn.rollback()
                    conn.execute('BEGIN IMMEDIATE')
                    meta=self._meta(conn)
                    conn.execute('UPDATE v4_request_identity SET high_water=? WHERE singleton=1',
                                 (max(observed,meta['high_water']),))
                    conn.commit()
                raise

    def _meta(self, conn, *, allow_enable=False):
        rows = conn.execute('SELECT * FROM v4_request_identity').fetchall()
        if (len(rows)!=1 or rows[0]['singleton']!=1 or rows[0]['version']!=2
                or type(rows[0]['signing_key']) is not bytes or len(rows[0]['signing_key'])!=32
                or type(rows[0]['high_water']) not in (int,float) or not isfinite(rows[0]['high_water'])
                or rows[0]['high_water'] < 0):
            raise ContractError('ledger_integrity')
        meta=rows[0]
        policy=meta['validity_seconds']
        if policy is not None and (type(policy) is not int or not 1 <= policy <= 3600):
            raise ContractError('ledger_integrity')
        if policy != self.validity_seconds and not (allow_enable and policy is None):
            raise ContractError('identity_policy_mismatch')
        return meta

    def _now(self, conn, meta) -> float:
        now=self.wall_clock.now()
        if type(now) not in (int,float) or not isfinite(now) or now < meta['high_water']:
            raise ContractError('identity_clock_rollback')
        conn.execute('UPDATE v4_request_identity SET high_water=? WHERE singleton=1', (now,))
        return now

    def _trusted_now(self) -> float | None:
        # Commit the high-water observation independently of a rejected claim.
        # Otherwise an expired/capacity failure could roll back the clock floor.
        if self.validity_seconds is None:
            return None
        with self._transaction() as conn:
            return self._now(conn,self._meta(conn))

    @staticmethod
    def _signature(key, request, identity):
        data={'metadata':asdict(request.metadata),'issued_at':identity.issued_at,'expires_at':identity.expires_at,
              'fingerprint':identity.fingerprint,'version':identity.version}
        encoded=json.dumps(data,sort_keys=True,separators=(',',':')).encode('utf-8')
        return hmac.new(key,encoded,'sha256').hexdigest()

    def mint(self, request: BrainRequest, *, route: str='core', tools: tuple[ToolCall,...]=()) -> IssuedRequest:
        """Trusted ingress creates a NEW request identity, never renews an old ID.

        A client retry must reuse the returned pair. Calling mint again is an
        explicit new operation requiring fresh native consent for a mutation.
        """
        if self.validity_seconds is None:
            raise ContractError('finite_identity_policy_required')
        if type(request) is not BrainRequest:
            raise ContractError('invalid_request')
        if request.cancellation.cancelled:
            raise ContractError('cancelled')
        issued=replace(request,metadata=replace(request.metadata,request_id='v4i-'+uuid4().hex))
        fingerprint=operation_fingerprint(issued,route,tools)
        with self._transaction() as conn:
            meta=self._meta(conn); now=self._now(conn,meta)
            identity=RequestIdentity(now,now+self.validity_seconds,fingerprint,'')
            identity=replace(identity,signature=self._signature(meta['signing_key'],issued,identity))
        return IssuedRequest(issued,identity)

    def _validate(self, conn, request, identity, route, tools, meta, now):
        if self.validity_seconds is None:
            if identity is not None:
                raise ContractError('finite_identity_policy_required')
            return None
        if (type(identity) is not RequestIdentity or identity.version!='shalini.identity/1'
                or any(type(v) not in (int,float) or not isfinite(v) for v in (identity.issued_at,identity.expires_at))
                or type(identity.fingerprint) is not str or len(identity.fingerprint)!=64
                or type(identity.signature) is not str or len(identity.signature)!=64
                or any(c not in '0123456789abcdef' for c in identity.fingerprint+identity.signature)
                or identity.expires_at-identity.issued_at != self.validity_seconds):
            raise ContractError('identity_required_or_invalid')
        expected=self._signature(meta['signing_key'],request,identity)
        if not hmac.compare_digest(identity.signature,expected):
            raise ContractError('identity_mismatch')
        if identity.fingerprint != operation_fingerprint(request,route,tools):
            raise ContractError('operation_mismatch')
        # Sample again under the claim's writer lock; an admission caller may
        # have been paused after the earlier independent high-water commit.
        now=self._now(conn,self._meta(conn))
        if identity.issued_at > now or identity.expires_at <= now:
            error=ContractError('identity_expired_or_future')
            error.observed_expiry_time=now
            raise error
        return now

    @staticmethod
    def _prune(conn, now):
        if now is not None:
            conn.execute('''DELETE FROM v4_request_execution WHERE EXISTS (
                SELECT 1 FROM v4_request_claims c WHERE c.project_id=v4_request_execution.project_id
                AND c.user_id=v4_request_execution.user_id AND c.request_id=v4_request_execution.request_id
                AND c.expires_at<=? AND c.terminal IS NOT NULL AND c.uncertain_effect=0)
                AND reconciliation='COMMITTED' AND NOT EXISTS (
                SELECT 1 FROM v4_request_execution e WHERE e.project_id=v4_request_execution.project_id
                AND e.user_id=v4_request_execution.user_id AND e.request_id=v4_request_execution.request_id
                AND e.reconciliation!='COMMITTED')''',(now,))
            return conn.execute('''DELETE FROM v4_request_claims
                WHERE expires_at<=? AND terminal IS NOT NULL AND uncertain_effect=0 AND NOT EXISTS(
                SELECT 1 FROM v4_request_execution e WHERE e.project_id=v4_request_claims.project_id
                AND e.user_id=v4_request_claims.user_id AND e.request_id=v4_request_claims.request_id)''',(now,)).rowcount
        return 0

    def prune(self) -> int:
        with self._transaction() as conn:
            meta=self._meta(conn)
            return self._prune(conn,self._now(conn,meta) if self.validity_seconds is not None else None)

    def validate_and_prune(self, request: BrainRequest, *, identity: RequestIdentity | None,
                           route: str, tools: tuple[ToolCall,...]) -> float:
        now=self._trusted_now()
        with self._transaction() as conn:
            meta=self._meta(conn)
            now=self._validate(conn,request,identity,route,tools,meta,now)
            self._prune(conn,now)
        return now

    def claim(self, request: BrainRequest, *, identity: RequestIdentity | None=None,
              route: str='core', tools: tuple[ToolCall,...]=()) -> None:
        m=request.metadata
        now=self._trusted_now()
        with self._transaction() as conn:
            meta=self._meta(conn); now=self._validate(conn,request,identity,route,tools,meta,now)
            legacy=conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='v4_request_legacy_claims'").fetchone()
            if legacy and conn.execute('SELECT 1 FROM v4_request_legacy_claims WHERE request_id=?',(m.request_id,)).fetchone():
                raise ContractError('duplicate_request')
            row=conn.execute('SELECT 1 FROM v4_request_claims WHERE project_id=? AND user_id=? AND request_id=?',
                             (m.project_id,m.user_id,m.request_id)).fetchone()
            if not row:
                row=conn.execute('SELECT 1 FROM v4_request_tombstones WHERE project_id=? AND user_id=? AND request_id=?',
                                 (m.project_id,m.user_id,m.request_id)).fetchone()
            if row:raise ContractError('duplicate_request')
            self._prune(conn,now)
            if conn.execute('SELECT count(*) FROM v4_request_claims').fetchone()[0]>=self.capacity:
                raise ContractError('claim_capacity')
            conn.execute('''INSERT INTO v4_request_claims(request_id,project_id,session_id,user_id,trace_id,
                            fingerprint,issued_at,expires_at) VALUES(?,?,?,?,?,?,?,?)''',
                         (m.request_id,m.project_id,m.session_id,m.user_id,m.trace_id,
                          identity.fingerprint if identity else operation_fingerprint(request,route,tools),identity.issued_at if identity else None,
                          identity.expires_at if identity else None))

    def finish(self, request: BrainRequest, outcome: 'LifecycleOutcome') -> bool:
        from .lifecycle import LifecycleOutcome, TERMINAL

        m=request.metadata
        if type(outcome) is not LifecycleOutcome or outcome.state not in TERMINAL or outcome.response.metadata != m:
            raise ContractError('claim_conflict')
        with self._transaction() as conn:
            self._meta(conn)
            unsettled=conn.execute('''SELECT count(*) FROM v4_request_execution WHERE project_id=? AND user_id=?
                AND request_id=? AND reconciliation IN ('INTENT','STARTED','UNCERTAIN')''',
                (m.project_id,m.user_id,m.request_id)).fetchone()[0]
            uncertain=outcome.uncertain_effect or bool(unsettled)
            terminal=outcome.state.value
            error_code=outcome.response.error.code if outcome.response.error else None
            if uncertain and terminal=='COMPLETED':
                terminal,error_code='FAILED','commit_outcome_unknown'
            conn.execute('''UPDATE v4_request_execution SET reconciliation='UNCERTAIN',outcome_at=?
                WHERE project_id=? AND user_id=? AND request_id=? AND reconciliation IN ('INTENT','STARTED')''',
                (time(),m.project_id,m.user_id,m.request_id))
            cursor=conn.execute('''UPDATE v4_request_claims SET terminal=?,verified_effects=?,uncertain_effect=?,error_code=?
                WHERE request_id=? AND project_id=? AND user_id=? AND session_id=? AND trace_id=? AND terminal IS NULL''',
                (terminal,outcome.verified_effects,int(uncertain),error_code,
                 m.request_id,m.project_id,m.user_id,m.session_id,m.trace_id))
            if cursor.rowcount!=1:raise ContractError('claim_conflict')
        return uncertain

    def inspect(self, request_id: str, project_id: str, user_id: str) -> dict | None:
        with self.store._get_connection() as conn:
            conn.execute('PRAGMA busy_timeout=50'); self._meta(conn)
            row=conn.execute('SELECT * FROM v4_request_claims WHERE request_id=? AND project_id=? AND user_id=?',
                             (request_id,project_id,user_id)).fetchone()
            if row is None:
                archived=conn.execute('SELECT payload,digest FROM v4_request_tombstones WHERE request_id=? AND project_id=? AND user_id=?',
                                      (request_id,project_id,user_id)).fetchone()
                if archived is None:return None
                if sha256(archived['payload'].encode()).hexdigest()!=archived['digest']:
                    raise ContractError('ledger_integrity')
                row=json.loads(archived['payload'])
                if row.get('reconciliation_version')!=1:raise ContractError('ledger_integrity')
            execution=[dict(r) for r in conn.execute('''SELECT step,tool,intent_at,start_at,outcome_at,reconciliation,operation_fingerprint
                FROM v4_request_execution WHERE request_id=? AND project_id=? AND user_id=? ORDER BY step''',
                (request_id,project_id,user_id))]
        result=dict(row)
        result['recovery']='inspect_only' if row['terminal'] is None else 'terminal_no_replay'
        result['reconciliation_required']=row['terminal'] is None or bool(row['uncertain_effect'])
        result['execution']=execution
        return result

    def execution_stage(self, request: BrainRequest, step: int, stage: str) -> None:
        """Metadata-only native-write journal; never grants or recovers consent."""
        if type(step) is not int or not 1<=step<=8 or stage not in ('STARTED','COMMITTED'):
            raise ContractError('invalid_execution_stage')
        m=request.metadata; key=(m.project_id,m.user_id,m.request_id)
        from brain.request_events import current_operation
        tool, fingerprint = current_operation() or ('write_text_file', None)
        with self._transaction() as conn:
            self._meta(conn)
            row=conn.execute('SELECT session_id,trace_id,terminal FROM v4_request_claims WHERE project_id=? AND user_id=? AND request_id=?',key).fetchone()
            if row is None or row['terminal'] is not None or row['session_id']!=m.session_id or row['trace_id']!=m.trace_id:
                raise ContractError('claim_conflict')
            now=time()
            if stage=='STARTED':
                conn.execute('''INSERT INTO v4_request_execution
                    (project_id,user_id,request_id,step,tool,intent_at,start_at,outcome_at,reconciliation,operation_fingerprint)
                    VALUES(?,?,?,?,?,?,?,?,?,?)''',
                             (*key,step,tool,now,now,None,'STARTED',fingerprint))
            else:
                changed=conn.execute('''UPDATE v4_request_execution SET outcome_at=?,reconciliation='COMMITTED'
                    WHERE project_id=? AND user_id=? AND request_id=? AND step=? AND reconciliation='STARTED'
                    AND tool=? AND operation_fingerprint IS ? ''',
                    (now,*key,step,tool,fingerprint))
                if changed.rowcount!=1:raise ContractError('execution_journal_conflict')

    def legacy_inventory(self) -> dict[str,int]:
        with self.store._get_connection() as conn:
            conn.execute('PRAGMA busy_timeout=50');self._meta(conn)
            rows=conn.execute('''SELECT terminal,uncertain_effect,count(*) AS n FROM v4_request_claims
                WHERE expires_at IS NULL GROUP BY terminal,uncertain_effect''').fetchall()
            result={'active':0,'completed':0,'failed':0,'cancelled':0,'uncertain':0,
                    'tombstones':conn.execute('SELECT count(*) FROM v4_request_tombstones').fetchone()[0]}
            for r in rows:
                result['active' if r['terminal'] is None else r['terminal'].lower()]+=r['n']
                if r['uncertain_effect']:result['uncertain']+=r['n']
            return result

    def reconcile_legacy(self, limit: int = 128) -> int:
        """Compact definite legacy records into bounded PERMANENT tombstones.

        This preserves full metadata and identity. It is working-set compaction,
        not disk shrinking, expiry or permission to repeat an old operation.
        """
        if type(limit) is not int or not 1<=limit<=1000:raise ContractError('invalid_reconciliation_limit')
        with self._transaction() as conn:
            self._meta(conn)
            rows=conn.execute('''SELECT c.* FROM v4_request_claims c WHERE expires_at IS NULL
                AND terminal IS NOT NULL AND uncertain_effect=0 AND NOT EXISTS (
                SELECT 1 FROM v4_request_execution e WHERE e.project_id=c.project_id AND e.user_id=c.user_id
                AND e.request_id=c.request_id AND e.reconciliation!='COMMITTED')
                ORDER BY project_id,user_id,request_id LIMIT ?''',(limit,)).fetchall()
            count=conn.execute('SELECT count(*) FROM v4_request_tombstones').fetchone()[0]
            if count+len(rows)>self.tombstone_capacity:raise ContractError('tombstone_capacity')
            for row in rows:
                payload=json.dumps({**dict(row),'reconciliation_version':1},sort_keys=True,separators=(',',':'))
                key=(row['project_id'],row['user_id'],row['request_id'])
                conn.execute('INSERT INTO v4_request_tombstones VALUES(?,?,?,?,?)',
                             (*key,payload,sha256(payload.encode()).hexdigest()))
                conn.execute('DELETE FROM v4_request_claims WHERE project_id=? AND user_id=? AND request_id=?',key)
            return len(rows)
