"""Private scoped extension of the EXISTING Brain database, not another database."""
from contextlib import contextmanager,closing
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from threading import Lock
from time import monotonic,time
import json
import re
import sqlite3
import math

from brain.contracts import ContractError
from brain.contracts.memory import (MemoryRecord,MemoryScope,MemoryProvenance,MemoryQuery,
    MemorySearchResult,MemoryRetentionPolicy,ConversationSession,require_memory_admission,identifier)


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False)
def terms(text):return sorted({w for w in re.findall(r'[^\W_]+',text.casefold()) if 2<=len(w)<=32})[:128]


class _Grant:
    """Nonserializable exact one-operation consent, not a user/model bool."""
    def __init__(self,store,request,operation,expires,clock,current):
        self.store,self.request,self.digest=store,request,sha256(canonical(operation).encode()).digest()
        self.expires,self.clock,self.current=expires,clock,current
        self.lock=Lock();self.used=False
    def consume(self,store,request,operation):
        with self.lock:
            if (self.used or self.store is not store or self.request is not request or not self.current()
                    or self.clock.now()>=self.expires or self.digest!=sha256(canonical(operation).encode()).digest()):
                raise ContractError('memory_access_denied')
            request.remaining(self.clock);self.used=True
    def recheck(self,operation):
        if (not self.used or not self.current() or self.clock.now()>=self.expires
                or self.digest!=sha256(canonical(operation).encode()).digest()):
            raise ContractError('memory_access_denied')
        self.request.remaining(self.clock)


class ContextStore:
    def __init__(self,store,scope,*,policy=MemoryRetentionPolicy(),wall=time):
        if type(scope) is not MemoryScope or type(policy) is not MemoryRetentionPolicy:
            raise ContractError('memory_validation_failed')
        self.store,self.scope,self.policy,self.wall=store,scope,policy,wall
        self._gate=Lock();self.closed=False
        self._connect=sqlite3.connect
        self._unsettled=None

    def _authorize(self,request):
        require_memory_admission(request)
        m=request.metadata
        if (m.project_id,m.user_id,m.session_id)!=self.scope.key:raise ContractError('memory_scope_mismatch')
        if self.closed:raise ContractError('memory_shutdown_incomplete')

    def _now(self):
        value=self.wall()
        if type(value) not in (float,int) or not math.isfinite(value) or not 1<=value<1e12:
            raise ContractError('memory_clock_invalid')
        return int(value)  # Retention timestamps have explicit one-second granularity.

    @contextmanager
    def _connection(self,check,*,schema=True):
        if not self._gate.acquire(timeout=.05):raise ContractError('memory_storage_busy')
        conn=None;expired=[None];until=monotonic()+.25
        def progress():
            try:
                check()
                if monotonic()>until:raise ContractError('memory_retrieval_failed')
            except ContractError as exc:expired[0]=exc.code;return 1
            return 0
        try:
            check();conn=self._connect(self.store.db_path,timeout=.05,check_same_thread=False)
            conn.row_factory=sqlite3.Row
            conn.execute('PRAGMA foreign_keys=ON');conn.execute('PRAGMA busy_timeout=50')
            conn.execute('PRAGMA cache_size=-2048');conn.execute('PRAGMA mmap_size=0')
            conn.set_progress_handler(progress,1000)
            if schema:
                row=conn.execute('SELECT version,clock_floor FROM v4_memory_schema WHERE singleton=1').fetchone()
                if row is None or row[0]!=1:raise ContractError('memory_schema_unsupported')
                now=self._now()
                if now<row[1]:raise ContractError('memory_clock_invalid')
                if now>row[1]:
                    conn.execute('BEGIN IMMEDIATE')
                    latest=conn.execute('SELECT clock_floor FROM v4_memory_schema WHERE singleton=1').fetchone()[0]
                    if now<latest:raise ContractError('memory_clock_invalid')
                    conn.execute('UPDATE v4_memory_schema SET clock_floor=? WHERE singleton=1',(now,));conn.commit()
            yield conn
        except sqlite3.Error as exc:
            if expired[0]:raise ContractError(expired[0]) from exc
            code=getattr(exc,'sqlite_errorcode',0)&255
            category={sqlite3.SQLITE_BUSY:'memory_storage_busy',sqlite3.SQLITE_LOCKED:'memory_storage_busy',
                      sqlite3.SQLITE_CORRUPT:'memory_storage_corrupt',sqlite3.SQLITE_NOTADB:'memory_storage_corrupt',
                      sqlite3.SQLITE_FULL:'memory_capacity_exceeded'}.get(code,'memory_storage_failed')
            raise ContractError(category) from exc
        finally:
            if conn is not None:
                try:conn.close()
                except Exception as exc:
                    self._unsettled=conn
                    raise ContractError('memory_shutdown_incomplete') from exc
            self._gate.release()

    def initialize(self,backup,*,fts=True):
        try:return self._initialize(backup,fts=fts)
        except ContractError as exc:
            if exc.code in ('memory_schema_unsupported','memory_storage_busy','memory_storage_corrupt'):raise
            raise ContractError('memory_migration_failed') from exc

    def _initialize(self,backup,*,fts=True):
        """Trusted explicit bootstrap only: consistent backup, additive atomic schema."""
        backup=Path(backup);database=Path(self.store.db_path).absolute()
        if backup.exists() or backup.is_symlink() or backup.absolute()==database or backup.parent.resolve()!=database.parent.resolve():
            raise ContractError('memory_migration_failed')
        started=monotonic()
        def check():
            if monotonic()-started>5:raise ContractError('memory_migration_failed')
        with self._connection(check,schema=False) as conn:
            if conn.execute("SELECT 1 FROM sqlite_master WHERE name='v4_memory_schema'").fetchone():
                if conn.execute('SELECT version FROM v4_memory_schema WHERE singleton=1').fetchone()[0]!=1:
                    raise ContractError('memory_schema_unsupported')
                if conn.execute('PRAGMA quick_check').fetchone()[0]!='ok' or conn.execute('PRAGMA foreign_key_check').fetchone():
                    raise ContractError('memory_storage_corrupt')
                tables={row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if not {'v4_memory_schema','v4_memory_sessions','v4_memory_records','v4_memory_terms','v4_memory_links'}<=tables:
                    raise ContractError('memory_schema_unsupported')
                return
            with closing(sqlite3.connect(backup)) as target:
                conn.backup(target,pages=32,progress=lambda *args:check(),sleep=.01)
                if target.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ContractError('memory_migration_failed')
            conn.execute('BEGIN IMMEDIATE')
            try:
                for sql in (
                    'CREATE TABLE v4_memory_schema(singleton INTEGER PRIMARY KEY CHECK(singleton=1),version INTEGER NOT NULL,fts INTEGER NOT NULL,clock_floor INTEGER NOT NULL)',
                    '''CREATE TABLE v4_memory_sessions(project TEXT NOT NULL REFERENCES projects(project_id),owner TEXT NOT NULL,session TEXT NOT NULL,
                       enabled INTEGER NOT NULL,revision INTEGER NOT NULL,expires REAL NOT NULL,source_id TEXT NOT NULL,
                       history_limit INTEGER NOT NULL,history_days INTEGER NOT NULL,PRIMARY KEY(project,owner,session))''',
                    '''CREATE TABLE v4_memory_records(row_key INTEGER PRIMARY KEY,project TEXT NOT NULL,owner TEXT NOT NULL,session TEXT NOT NULL,
                       record_id TEXT NOT NULL,category TEXT NOT NULL,content TEXT NOT NULL,created REAL NOT NULL,updated REAL NOT NULL,
                       expires REAL NOT NULL,origin TEXT NOT NULL,source_id TEXT NOT NULL,revision INTEGER NOT NULL,deleted INTEGER NOT NULL,
                       UNIQUE(project,owner,session,record_id),FOREIGN KEY(project) REFERENCES projects(project_id))''',
                    'CREATE INDEX v4_memory_recent ON v4_memory_records(project,owner,session,category,deleted,updated DESC,row_key DESC)',
                    '''CREATE TABLE v4_memory_terms(project TEXT NOT NULL,owner TEXT NOT NULL,session TEXT NOT NULL,term TEXT NOT NULL,
                       record_key INTEGER NOT NULL REFERENCES v4_memory_records(row_key),updated REAL NOT NULL,
                       PRIMARY KEY(project,owner,session,term,record_key))''',
                    'CREATE INDEX v4_memory_term_recent ON v4_memory_terms(project,owner,session,term,updated DESC,record_key DESC)',
                    '''CREATE TABLE v4_memory_links(turn_key INTEGER NOT NULL REFERENCES v4_memory_records(row_key),
                       source_key INTEGER NOT NULL REFERENCES v4_memory_records(row_key),revision INTEGER NOT NULL,
                       PRIMARY KEY(turn_key,source_key))''',
                ):check();conn.execute(sql)
                enabled=0
                if fts:
                    try:
                        conn.execute("CREATE VIRTUAL TABLE v4_memory_fts USING fts5(content,tokenize='unicode61')");enabled=1
                    except sqlite3.OperationalError as exc:
                        if 'no such module' not in str(exc):raise
                conn.execute('INSERT INTO v4_memory_schema VALUES(1,1,?,?)',(enabled,self._now()));check();conn.commit()
            except BaseException:conn.rollback();raise

    @staticmethod
    def _record(row):
        return MemoryRecord(row['record_id'],MemoryScope(row['project'],row['owner'],row['session']),row['category'],
                            row['content'],row['created'],row['updated'],row['expires'],
                            MemoryProvenance(row['origin'],row['source_id']),row['revision'],bool(row['deleted']))

    def _get(self,conn,record_id):
        return conn.execute('SELECT * FROM v4_memory_records WHERE project=? AND owner=? AND session=? AND record_id=?',
                            (*self.scope.key,record_id)).fetchone()

    def get(self,request,record_id,check):
        self._authorize(request);identifier(record_id)
        with self._connection(check) as conn:row=self._get(conn,record_id)
        check()
        if row is None or row['deleted']:raise ContractError('memory_not_found')
        if row['expires']<=self._now():raise ContractError('memory_expired')
        return self._record(row)

    def _expired_delete_snapshot(self,request,record_id,check):
        self._authorize(request);identifier(record_id)
        with self._connection(check) as conn:row=self._get(conn,record_id)
        if row is None or row['deleted']:raise ContractError('memory_not_found')
        return row['revision'],sha256(row['content'].encode()).hexdigest()

    def session(self,request,check):
        self._authorize(request)
        with self._connection(check) as conn:
            row=conn.execute('SELECT * FROM v4_memory_sessions WHERE project=? AND owner=? AND session=?',self.scope.key).fetchone()
        check()
        return (ConversationSession(self.scope,bool(row['enabled']) and row['expires']>self._now(),row['revision'],row['expires'],row['history_limit'],row['history_days'])
                if row else ConversationSession(self.scope,False,0,0,self.policy.history_limit,self.policy.history_days))

    def recent(self,request,check,*,limit=None,category='turn',for_context=False):
        self._authorize(request);count=self.policy.recent_limit if limit is None else limit
        if type(count) is not int or not 0<=count<=8 or category not in ('explicit','turn'):raise ContractError('memory_validation_failed')
        with self._connection(check) as conn:
            rows=conn.execute('''SELECT r.* FROM v4_memory_records r WHERE project=? AND owner=? AND session=?
                AND category=? AND deleted=0 AND expires>? AND (?=0 OR NOT EXISTS(
                  SELECT 1 FROM v4_memory_links l JOIN v4_memory_records s ON s.row_key=l.source_key
                  WHERE l.turn_key=r.row_key AND (s.deleted=1 OR s.expires<=? OR s.revision!=l.revision)))
                ORDER BY updated DESC,row_key DESC LIMIT ?''',
                (*self.scope.key,category,self._now(),int(for_context),self._now(),count)).fetchall()
        check();return [MemorySearchResult(self._record(row),'recent',0) for row in rows]

    def search(self,request,query,check):
        self._authorize(request)
        if type(query) is not MemoryQuery:raise ContractError('memory_validation_failed')
        words=terms(query.text)[:8]
        if not words:return []
        with self._connection(check) as conn:
            candidates=set()
            for word in words:
                check()
                rows=conn.execute('''SELECT t.record_key FROM v4_memory_terms t INDEXED BY v4_memory_term_recent
                     JOIN v4_memory_records r ON r.row_key=t.record_key
                     WHERE t.project=? AND t.owner=? AND t.session=? AND t.term=? AND r.category='explicit' AND r.deleted=0 AND r.expires>?
                     ORDER BY t.updated DESC,t.record_key DESC LIMIT ?''',
                     (*self.scope.key,word,self._now(),max(1,self.policy.candidates//8))).fetchall()
                candidates.update(row[0] for row in rows)
            results=[];has_fts=bool(conn.execute('SELECT fts FROM v4_memory_schema').fetchone()[0])
            expression=' OR '.join('"'+word+'"' for word in words)
            for key in sorted(candidates):
                check()
                row=conn.execute('''SELECT * FROM v4_memory_records WHERE row_key=? AND project=? AND owner=? AND session=?
                                   AND deleted=0 AND expires>?''',(key,*self.scope.key,self._now())).fetchone()
                if row is None or row['category']!='explicit':continue
                if has_fts:
                    try:
                        if not conn.execute('SELECT rowid FROM v4_memory_fts WHERE rowid=? AND content MATCH ?', (key,expression)).fetchone():continue
                    except sqlite3.OperationalError as exc:
                        if 'no such module' not in str(exc):raise
                        has_fts=False
                record=self._record(row);hits=len(set(words)&set(terms(record.content)))
                if hits:results.append(MemorySearchResult(record,'fts5+keyword' if has_fts else 'indexed-keyword',hits))
        check()
        results.sort(key=lambda x:(-x.keyword_hits,-x.record.updated,x.record.record_id))
        unique=[];seen=set()
        for result in results:
            digest=sha256(result.record.content.casefold().encode()).digest()
            if digest not in seen:seen.add(digest);unique.append(result)
        return unique[:min(query.limit,self.policy.results)]

    def dependencies(self,request,sources,check):
        self._authorize(request);dependencies={}
        with self._connection(check) as conn:
            for item in sources:
                check();row=self._get(conn,item.record.record_id)
                self._valid_dependency(row,item.record.revision)
                dependencies[row['record_id']]=row['revision']
                links=conn.execute('''SELECT r.*,l.revision AS linked_revision FROM v4_memory_links l
                    JOIN v4_memory_records r ON r.row_key=l.source_key WHERE l.turn_key=? LIMIT 129''',(row['row_key'],)).fetchall()
                for linked in links:
                    self._valid_dependency(linked,linked['linked_revision'])
                    dependencies[linked['record_id']]=linked['revision']
                if len(dependencies)>128:raise ContractError('memory_capacity_exceeded')
        return tuple(sorted(dependencies.items()))

    def _valid_dependency(self,row,revision):
        if row is None or row['deleted']:raise ContractError('memory_not_found')
        if (row['project'],row['owner'],row['session'])!=self.scope.key:raise ContractError('memory_scope_mismatch')
        if row['expires']<=self._now():raise ContractError('memory_expired')
        if row['revision']!=revision:raise ContractError('memory_conflict')

    def validate_dependencies(self,request,dependencies,check):
        self._authorize(request)
        if len(dependencies)>128:raise ContractError('memory_capacity_exceeded')
        if not dependencies:return
        with self._connection(check) as conn:
            for record_id,revision in dependencies:
                check();self._valid_dependency(self._get(conn,record_id),revision)

    def write(self,request,operation,grant,check):
        state=[False]
        try:return self._write(request,operation,grant,check,state)
        except BaseException as exc:
            if state[0]:raise ContractError('memory_write_uncertain') from exc
            raise

    def _write(self,request,operation,grant,check,state):
        self._authorize(request)
        if type(grant) is not _Grant:raise ContractError('memory_access_denied')
        grant.consume(self,request,operation)
        action=operation['action'];result=None
        with self._connection(check) as conn:
            conn.execute('BEGIN IMMEDIATE');committing=False
            try:
                check();now=self._now()
                if action=='session':
                    old=conn.execute('SELECT revision FROM v4_memory_sessions WHERE project=? AND owner=? AND session=?',self.scope.key).fetchone()
                    revision=old[0] if old else 0
                    if revision!=operation['revision']:raise ContractError('memory_conflict')
                    if old is None and conn.execute('SELECT COUNT(*) FROM v4_memory_sessions').fetchone()[0]>=5000:
                        raise ContractError('memory_capacity_exceeded')
                    conn.execute('INSERT INTO v4_memory_sessions VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(project,owner,session) DO UPDATE SET enabled=excluded.enabled,revision=excluded.revision,expires=excluded.expires,source_id=excluded.source_id,history_limit=excluded.history_limit,history_days=excluded.history_days',
                                 (*self.scope.key,int(operation['enabled']),revision+1,now+operation['days']*86400,
                                  request.metadata.request_id,self.policy.history_limit,operation['days']))
                    conn.execute("UPDATE v4_memory_records SET expires=?,revision=revision+1,updated=? WHERE project=? AND owner=? AND session=? AND category='turn' AND deleted=0 AND expires>?",
                                 (now+operation['days']*86400,now,*self.scope.key,now+operation['days']*86400))
                    result=('session',revision+1)
                else:
                    target=operation['id'];old=self._get(conn,target)
                    if action=='create':
                        if old is not None:raise ContractError('memory_conflict')
                        count=conn.execute('SELECT COUNT(*) FROM v4_memory_records WHERE project=? AND owner=? AND session=?',self.scope.key).fetchone()[0]
                        total=conn.execute('SELECT COUNT(*) FROM v4_memory_records').fetchone()[0]
                        pages=conn.execute('PRAGMA page_count').fetchone()[0];page_size=conn.execute('PRAGMA page_size').fetchone()[0]
                        if count>=self.policy.record_limit or total>=50000 or pages*page_size>=128*1024**2:
                            raise ContractError('memory_capacity_exceeded')
                        if operation.get('category')=='turn':
                            session=conn.execute('SELECT * FROM v4_memory_sessions WHERE project=? AND owner=? AND session=?',self.scope.key).fetchone()
                            if (session is None or not session['enabled'] or session['expires']<=now
                                    or session['revision']!=operation['session_revision']):raise ContractError('memory_access_denied')
                            if len(operation.get('dependencies',()))>128:raise ContractError('memory_capacity_exceeded')
                            for source,revision in operation.get('dependencies',()):
                                self._valid_dependency(self._get(conn,source),revision)
                        record=MemoryRecord(target,self.scope,operation.get('category','explicit'),operation['content'],now,now,
                                            (min(now+operation['days']*86400,session['expires']) if operation.get('category')=='turn' else now+operation['days']*86400),
                                            MemoryProvenance(operation.get('origin','user'),request.metadata.request_id))
                        conn.execute('INSERT INTO v4_memory_records(project,owner,session,record_id,category,content,created,updated,expires,origin,source_id,revision,deleted) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,0)',
                                     (*self.scope.key,target,record.category,record.content,now,now,record.expires,record.provenance.origin,record.provenance.source_id,1))
                    else:
                        if old is None or old['deleted']:raise ContractError('memory_not_found')
                        if old['revision']!=operation['revision']:raise ContractError('memory_conflict')
                        if operation.get('observed_hash')!=sha256(old['content'].encode()).hexdigest():raise ContractError('memory_conflict')
                        if action=='update' and old['expires']<=now:raise ContractError('memory_expired')
                        conn.execute('UPDATE v4_memory_records SET content=?,origin=?,source_id=?,updated=?,revision=revision+1,deleted=? WHERE row_key=?',
                            (operation['content'] if action=='update' else '',operation.get('origin','user'),request.metadata.request_id,now,int(action in ('delete','expire')),old['row_key']))
                    row=self._get(conn,target);key=row['row_key']
                    if operation.get('category')=='turn':
                        for source,revision in operation.get('dependencies',()):
                            source_row=self._get(conn,source)
                            conn.execute('INSERT INTO v4_memory_links VALUES(?,?,?)',(key,source_row['row_key'],revision))
                    conn.execute('DELETE FROM v4_memory_terms WHERE record_key=?',(key,))
                    has_fts=conn.execute('SELECT fts FROM v4_memory_schema').fetchone()[0]
                    if has_fts:conn.execute('DELETE FROM v4_memory_fts WHERE rowid=?',(key,))
                    if not row['deleted']:
                        conn.executemany('INSERT INTO v4_memory_terms VALUES(?,?,?,?,?,?)',
                                         [(*self.scope.key,term,key,now) for term in terms(row['content'])])
                        if has_fts:conn.execute('INSERT INTO v4_memory_fts(rowid,content) VALUES(?,?)',(key,row['content']))
                    if operation.get('category')=='turn':
                        retired=conn.execute('''SELECT row_key FROM v4_memory_records WHERE project=? AND owner=? AND session=?
                            AND category='turn' AND deleted=0 ORDER BY updated DESC,row_key DESC LIMIT 1 OFFSET ?''',
                            (*self.scope.key,min(self.policy.history_limit,session['history_limit']))).fetchone()
                        if retired:
                            conn.execute("UPDATE v4_memory_records SET content='',deleted=1,revision=revision+1,updated=? WHERE row_key=?",(now,retired[0]))
                            conn.execute('DELETE FROM v4_memory_terms WHERE record_key=?',(retired[0],))
                            if has_fts:conn.execute('DELETE FROM v4_memory_fts WHERE rowid=?',(retired[0],))
                    result=(target,row['revision'])
                check();grant.recheck(operation);committing=True;state[0]=True;conn.commit()
                if action=='session':
                    receipt=conn.execute('SELECT revision FROM v4_memory_sessions WHERE project=? AND owner=? AND session=?',self.scope.key).fetchone()
                else:receipt=conn.execute('SELECT revision FROM v4_memory_records WHERE project=? AND owner=? AND session=? AND record_id=?',(*self.scope.key,result[0])).fetchone()
                if receipt is None or receipt[0]!=result[1]:raise ContractError('memory_write_uncertain')
            except BaseException as exc:
                try:conn.rollback()
                except sqlite3.Error:raise ContractError('memory_write_uncertain') from exc
                if committing:raise ContractError('memory_write_uncertain') from exc
                raise
        return result

    def close(self):
        if self._unsettled is not None:
            try:self._unsettled.close()
            except Exception as exc:raise ContractError('memory_shutdown_incomplete') from exc
            self._unsettled=None;self._gate.release()
        if not self._gate.acquire(blocking=False):raise ContractError('memory_shutdown_incomplete')
        try:self.closed=True
        finally:self._gate.release()
