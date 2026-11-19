"""Operator-only finite identity preflight/backup/adoption; never changes UI defaults."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
import json
from pathlib import Path
import sqlite3
from time import monotonic
import tomllib

from .api import ContractError
from .request_claims import SQLiteRequestClaims
from brain.knowledge.sqlite_store import BrainSQLiteStore

@dataclass(frozen=True)
class IdentityRolloutConfig:
    enabled: bool=False
    validity_seconds: int=300
    capacity: int=128
    tombstone_capacity: int=10000
    version: int=1

    def __post_init__(self):
        if (type(self.enabled) is not bool or type(self.version) is not int or self.version!=1
                or type(self.validity_seconds) is not int or not 1<=self.validity_seconds<=3600
                or type(self.capacity) is not int or not 1<=self.capacity<=10000
                or type(self.tombstone_capacity) is not int or not 1<=self.tombstone_capacity<=100000):
            raise ContractError('invalid_rollout_config')

    @classmethod
    def from_toml(cls,text: str):
        try:
            value=tomllib.loads(text)
            if set(value)!={'finite_identity'} or not isinstance(value['finite_identity'],dict):
                raise ValueError()
            return cls(**value['finite_identity'])
        except (ValueError,TypeError) as exc:
            raise ContractError('invalid_rollout_config') from exc

@dataclass(frozen=True)
class RolloutPreflight:
    schema: str
    policy: int | None
    counts: dict[str,int]
    digest: str

@dataclass(frozen=True)
class PreparedRollout:
    source: Path
    backup: Path
    config: IdentityRolloutConfig
    preflight: RolloutPreflight
    backup_sha256: str

@contextmanager
def _reader(path: Path):
    if not path.is_file():raise ContractError('rollout_database_missing')
    try:
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=.05)) as conn:
            conn.row_factory=sqlite3.Row;conn.execute('PRAGMA busy_timeout=50');conn.execute('BEGIN')
            yield conn
    except sqlite3.Error as exc:
        raise ContractError('ledger_storage_failure') from exc

_TABLES=('v4_request_claims','v4_request_identity','v4_request_legacy_claims',
         'v4_request_tombstones','v4_request_execution')

def preflight(database: Path, config: IdentityRolloutConfig=IdentityRolloutConfig()) -> RolloutPreflight:
    """Read-only snapshot: no store construction or schema migration."""
    with _reader(Path(database)) as conn:
        if conn.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ContractError('ledger_integrity')
        columns={r['name'] for r in conn.execute('PRAGMA table_info(v4_request_claims)')}
        if not columns:schema='uninitialized'
        elif columns==SQLiteRequestClaims._OLD:schema='legacy8'
        elif columns==SQLiteRequestClaims._NEW:schema='v2'
        else:raise ContractError('ledger_integrity')
        names={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        policy=None
        if 'v4_request_identity' in names:
            rows=conn.execute('''SELECT singleton,version,validity_seconds,high_water,
                typeof(signing_key) AS key_type,length(signing_key) AS n FROM v4_request_identity''').fetchall()
            if (len(rows)!=1 or rows[0]['singleton']!=1 or rows[0]['version']!=2 or rows[0]['n']!=32
                    or rows[0]['key_type']!='blob' or type(rows[0]['high_water']) not in (int,float)
                    or not isfinite(rows[0]['high_water']) or rows[0]['high_water']<0):raise ContractError('ledger_integrity')
            policy=rows[0]['validity_seconds']
            if policy is not None and (type(policy) is not int or not 1<=policy<=3600):raise ContractError('ledger_integrity')
            if policy is not None and policy!=config.validity_seconds:raise ContractError('identity_policy_mismatch')
        elif schema=='v2':raise ContractError('ledger_integrity')
        digest=sha256();counts={}
        for table in _TABLES:
            digest.update(table.encode())
            counts[table]=0
            if table in names:
                for row in conn.execute('SELECT * FROM '+table+' ORDER BY rowid'):
                    values=[v.hex() if isinstance(v,bytes) else v for v in row]
                    digest.update(json.dumps(values,ensure_ascii=True,separators=(',',':')).encode())
                    counts[table]+=1
        return RolloutPreflight(schema,policy,counts,digest.hexdigest())

def _file_digest(path: Path):
    digest=sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda:source.read(65536),b''):digest.update(chunk)
    return digest.hexdigest()

def prepare_rollout(database: Path, backup: Path, config: IdentityRolloutConfig,
                    timeout: float=5) -> PreparedRollout:
    if type(timeout) not in (int,float) or not 0<timeout<=30:raise ContractError('invalid_backup_timeout')
    database,backup=Path(database).resolve(),Path(backup).resolve()
    report=preflight(database,config)
    if database==backup:raise ContractError('invalid_backup_target')
    try:
        with backup.open('xb'):pass
    except FileExistsError as exc:raise ContractError('backup_already_exists') from exc
    deadline=monotonic()+timeout
    def progress(*_):
        if monotonic()>=deadline:raise ContractError('backup_timeout')
    with _reader(database) as source,closing(sqlite3.connect(backup,timeout=.05)) as destination:
        source.backup(destination,pages=64,progress=progress,sleep=.01)
    copy=preflight(backup,config)
    if copy.digest!=report.digest:raise ContractError('rollout_source_changed')
    return PreparedRollout(database,backup,config,report,_file_digest(backup))

def _verify(plan: PreparedRollout):
    if type(plan) is not PreparedRollout:raise ContractError('invalid_rollout_plan')
    if _file_digest(plan.backup)!=plan.backup_sha256:raise ContractError('backup_changed')
    if preflight(plan.backup,plan.config).digest!=plan.preflight.digest:raise ContractError('backup_changed')
    if preflight(plan.source,plan.config).digest!=plan.preflight.digest:raise ContractError('rollout_source_changed')

def rollback_prepared(plan: PreparedRollout) -> str:
    """Before activation source is unchanged, so rollback is a verified no-op.

    Never restore a stale backup over a database containing newer effects.
    """
    _verify(plan)
    return 'source_unchanged'

def activate_rollout(plan: PreparedRollout, *, operator_approved: bool=False,
                     owners_settled: bool=False) -> SQLiteRequestClaims:
    if type(plan) is not PreparedRollout or not plan.config.enabled:
        raise ContractError('rollout_not_enabled')
    if operator_approved is not True or owners_settled is not True:
        raise ContractError('rollout_approval_required')
    _verify(plan)
    # This is the irreversible policy boundary. No automatic restore/downgrade.
    return SQLiteRequestClaims(BrainSQLiteStore(str(plan.source)),capacity=plan.config.capacity,
        validity_seconds=plan.config.validity_seconds,tombstone_capacity=plan.config.tombstone_capacity)
