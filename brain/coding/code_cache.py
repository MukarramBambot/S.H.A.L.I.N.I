"""SHALINI Brain V2 — Incremental CodeCache Engine.
Parses codebases into semantic units (functions, classes, methods) with AST,
indexes them in SQLite with FTS5, and formats compact TOON line locators
(file:start_line-end_line) for token-budgeted agent retrieval.
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional
import os
import ast
import hashlib
import time
import stat
from pathlib import Path

from ..knowledge.sqlite_store import BrainSQLiteStore
_SOURCE_LIMIT = 1024 * 1024


def _source_snapshot(path):
    """Return bounded bytes and a versioned identity, or refuse uncertain sources."""
    try:
        if os.path.normcase(os.path.realpath(path)) != os.path.normcase(path):
            return None
        before = os.lstat(path)
        if not stat.S_ISREG(before.st_mode) or before.st_size > _SOURCE_LIMIT or before.st_nlink != 1:
            return None
        with open(path, "rb") as source:
            opened = os.fstat(source.fileno())
            data = source.read(_SOURCE_LIMIT + 1)
            after = os.fstat(source.fileno())
        current = os.lstat(path)
    except OSError:
        return None

    def identity(info):
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_nlink

    # Windows path and handle stats can expose different ctime values.
    if len(data) != after.st_size or len(data) > _SOURCE_LIMIT or not (
        identity(before) == identity(opened) == identity(after) == identity(current)
        and before.st_ctime_ns == current.st_ctime_ns
        and opened.st_ctime_ns == after.st_ctime_ns
    ):
        return None
    digest = hashlib.sha256(data).hexdigest()
    return data, f"2:{identity(after)}:{digest}", after.st_mtime


@dataclass
class CodeChunk:
    chunk_id: str
    project_id: str
    file_path: str
    symbol_name: str
    symbol_type: str  # function, class, method, module
    start_line: int
    end_line: int
    content: str
    docstring: Optional[str] = None
    file_mtime: float = 0.0
    content_hash: str = ""


class CodeCacheIndex:
    """Zero-dependency, deterministic code index for fast repository intelligence."""

    def __init__(self, store: Optional[BrainSQLiteStore] = None):
        self.store = store or BrainSQLiteStore()
        self._init_codecache_tables()

    def _init_codecache_tables(self):
        with self.store._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS code_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    symbol_name TEXT NOT NULL,
                    symbol_type TEXT NOT NULL,
                    start_line INTEGER NOT NULL,
                    end_line INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    docstring TEXT,
                    file_mtime REAL NOT NULL,
                    content_hash TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_code_chunks_proj_file 
                ON code_chunks(project_id, file_path);
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_code_chunks_symbol 
                ON code_chunks(project_id, symbol_name);
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS code_sources (
                    project_id TEXT NOT NULL, file_path TEXT NOT NULL, fingerprint TEXT NOT NULL,
                    PRIMARY KEY(project_id, file_path)
                )
            """)
            conn.commit()

    def index_file(self, project_id: str, file_path: str, force: bool = False) -> List[CodeChunk]:
        """Index or update a single file using AST parsing."""
        norm_path = os.path.abspath(file_path)
        if not self._in_scope(norm_path, self._project_root(project_id)):
            return []
        snapshot = _source_snapshot(norm_path)
        with self.store._get_connection() as conn:
            cached = self._fingerprint(conn, project_id, norm_path)
        if snapshot is None:
            self._prune(project_id, norm_path, cached)
            return []
        data, fingerprint, mtime = snapshot
        if not force and cached == fingerprint:
            return []
        chunks = self._parse_file(project_id, norm_path, mtime, data)
        return chunks if self._save_chunks(project_id, norm_path, chunks, fingerprint) else []

    def index_directory(self, project_id: str, directory_path: str, max_files: int = 100) -> Dict[str, Any]:
        """Recursively index a repository directory with incremental freshness checks."""
        norm_dir = os.path.abspath(directory_path)
        scanned = 0
        updated = 0
        total_chunks = 0

        for root, dirs, files in os.walk(norm_dir):
            # Keep backups and linked directories out of the selected repository index.
            dirs[:] = [d for d in dirs if not d.startswith((".", "_backup"))
                       and d not in ("__pycache__", "venv")
                       and not os.path.islink(os.path.join(root, d))
                       and not getattr(os.path, "isjunction", os.path.islink)(os.path.join(root, d))]
            for f in files:
                if f.endswith(".py") and not os.path.islink(os.path.join(root, f)):
                    full_p = os.path.join(root, f)
                    indexed_chunks = self.index_file(project_id, full_p)
                    scanned += 1
                    if indexed_chunks:
                        updated += 1
                        total_chunks += len(indexed_chunks)
                    if scanned >= max_files:
                        break
            if scanned >= max_files:
                break

        return {
            "project_id": project_id,
            "directory": norm_dir,
            "scanned_files": scanned,
            "updated_files": updated,
            "total_new_chunks": total_chunks,
        }

    def _parse_file(self, project_id: str, file_path: str, mtime: float, data: bytes) -> List[CodeChunk]:
        file_key = hashlib.sha256(f"{project_id}\0{file_path}".encode()).hexdigest()[:24]
        chunks = []
        try:
            code_text = data.decode("utf-8-sig")
            lines = code_text.splitlines()
            tree = ast.parse(code_text, filename=file_path)
        except (SyntaxError, UnicodeError, ValueError, RecursionError):
            return chunks

        for node in ast.iter_child_nodes(tree):
            if isinstance(node, ast.ClassDef):
                c_start = node.lineno
                c_end = getattr(node, "end_lineno", c_start + len(node.body))
                c_code = "\n".join(lines[c_start - 1:c_end])
                c_hash = hashlib.sha256(c_code.encode()).hexdigest()[:12]
                chunk_id = f"{file_key}_{node.name}_{c_start}"
                
                doc = ast.get_docstring(node)
                chunks.append(CodeChunk(
                    chunk_id=chunk_id,
                    project_id=project_id,
                    file_path=file_path,
                    symbol_name=node.name,
                    symbol_type="class",
                    start_line=c_start,
                    end_line=c_end,
                    content=c_code,
                    docstring=doc,
                    file_mtime=mtime,
                    content_hash=c_hash,
                ))

                # Parse methods inside class
                for child in node.body:
                    if isinstance(child, ast.FunctionDef):
                        m_start = child.lineno
                        m_end = getattr(child, "end_lineno", m_start + len(child.body))
                        m_code = "\n".join(lines[m_start - 1:m_end])
                        m_hash = hashlib.sha256(m_code.encode()).hexdigest()[:12]
                        m_chunk_id = f"{chunk_id}_{child.name}_{m_start}"
                        m_doc = ast.get_docstring(child)
                        chunks.append(CodeChunk(
                            chunk_id=m_chunk_id,
                            project_id=project_id,
                            file_path=file_path,
                            symbol_name=f"{node.name}.{child.name}",
                            symbol_type="method",
                            start_line=m_start,
                            end_line=m_end,
                            content=m_code,
                            docstring=m_doc,
                            file_mtime=mtime,
                            content_hash=m_hash,
                        ))

            elif isinstance(node, ast.FunctionDef):
                f_start = node.lineno
                f_end = getattr(node, "end_lineno", f_start + len(node.body))
                f_code = "\n".join(lines[f_start - 1:f_end])
                f_hash = hashlib.sha256(f_code.encode()).hexdigest()[:12]
                chunk_id = f"{file_key}_{node.name}_{f_start}"
                doc = ast.get_docstring(node)
                chunks.append(CodeChunk(
                    chunk_id=chunk_id,
                    project_id=project_id,
                    file_path=file_path,
                    symbol_name=node.name,
                    symbol_type="function",
                    start_line=f_start,
                    end_line=f_end,
                    content=f_code,
                    docstring=doc,
                    file_mtime=mtime,
                    content_hash=f_hash,
                ))

        return chunks

    @staticmethod
    def _fingerprint(conn, project_id, path):
        row = conn.execute("SELECT fingerprint FROM code_sources WHERE project_id = ? AND file_path = ?",
                           (project_id, path)).fetchone()
        return row["fingerprint"] if row else None

    def _project_root(self, project_id):
        root = (self.store.get_project(project_id) or {}).get("root_path")
        return Path(root).resolve() if root else None

    @staticmethod
    def _in_scope(path, root):
        try:
            return root is None or Path(path).resolve().is_relative_to(root)
        except (OSError, RuntimeError):
            return False

    def _delete_source(self, conn, project_id, path):
        conn.execute(f"""
            DELETE FROM {self.store.fts_table} WHERE project_id = ? AND entity_type = 'CODE_CHUNK'
            AND entity_id IN (SELECT chunk_id FROM code_chunks WHERE project_id = ? AND file_path = ?)
        """, (project_id, project_id, path))
        conn.execute("DELETE FROM code_chunks WHERE project_id = ? AND file_path = ?", (project_id, path))
        conn.execute("DELETE FROM code_sources WHERE project_id = ? AND file_path = ?", (project_id, path))

    def _prune(self, project_id, path, fingerprint):
        with self.store._get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if self._fingerprint(conn, project_id, path) != fingerprint:
                return
            current = _source_snapshot(path)
            if fingerprint is None or current is None or current[1] != fingerprint:
                self._delete_source(conn, project_id, path)

    def _save_chunks(self, project_id: str, file_path: str, chunks: List[CodeChunk], fingerprint):
        now = time.time()
        with self.store._get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            current = _source_snapshot(file_path)
            if current is None or current[1] != fingerprint:
                return False
            fts_table = self.store.fts_table
            self._delete_source(conn, project_id, file_path)
            conn.execute("INSERT INTO code_sources VALUES (?, ?, ?)", (project_id, file_path, fingerprint))
            for c in chunks:
                conn.execute("""
                    INSERT INTO code_chunks (
                        chunk_id, project_id, file_path, symbol_name, symbol_type,
                        start_line, end_line, content, docstring, file_mtime, content_hash, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    c.chunk_id, c.project_id, c.file_path, c.symbol_name, c.symbol_type,
                    c.start_line, c.end_line, c.content, c.docstring, c.file_mtime, c.content_hash, now
                ))
                conn.execute(f"""
                    INSERT INTO {fts_table} (entity_id, project_id, entity_type, title, content)
                    VALUES (?, ?, 'CODE_CHUNK', ?, ?)
                """, (
                    c.chunk_id, c.project_id, f"{c.symbol_type} {c.symbol_name}",
                    f"{c.symbol_name} ({c.symbol_type})\nFile: {c.file_path}:{c.start_line}-{c.end_line}\n"
                    f"{c.docstring or ''}\n{c.content[:200]}",
                ))
        return True

    def search_symbols(self, project_id: str, query: str, limit: int = 5) -> List[CodeChunk]:
        """Return only a bounded set of chunks whose source still matches."""
        limit = max(0, min(limit, 20))
        if not limit or not query.strip():
            return []
        root = self._project_root(project_id)
        stale = {}
        results = []
        with self.store._get_connection() as conn:
            conn.execute("BEGIN")
            rows = conn.execute("""
                SELECT * FROM code_chunks WHERE project_id = ? AND instr(lower(symbol_name), lower(?)) > 0
                ORDER BY length(symbol_name), chunk_id LIMIT ?
            """, (project_id, query, limit * 3)).fetchall()
            checked = {}
            def validate(candidates):
                for row in candidates:
                    if len(results) == limit:
                        return
                    path = row["file_path"]
                    if path not in checked:
                        if len(checked) >= min(12, limit * 2):
                            continue
                        if not self._in_scope(path, root):
                            checked[path] = False
                            continue
                        fingerprint = self._fingerprint(conn, project_id, path)
                        snapshot = _source_snapshot(path) if fingerprint else None
                        checked[path] = snapshot is not None and snapshot[1] == fingerprint
                        if not checked[path]:
                            stale[path] = fingerprint
                    if checked[path]:
                        results.append(CodeChunk(**{k: row[k] for k in row.keys() if k != "updated_at"}))

            validate(rows)
            if not results:
                hits = self.store.search_fts(query=query, project_id=project_id, limit=limit * 3,
                                             entity_type="CODE_CHUNK")
                known = {row["chunk_id"] for row in rows}
                fallback = []
                for hit in hits:
                    if hit["entity_id"] in known:
                        continue
                    row = conn.execute("SELECT * FROM code_chunks WHERE chunk_id = ? AND project_id = ?",
                                       (hit["entity_id"], project_id)).fetchone()
                    if row:
                        fallback.append(row)
                validate(fallback)
        for path, fingerprint in stale.items():
            self._prune(project_id, path, fingerprint)
        return results

    def format_toon_locators(self, chunks: List[CodeChunk]) -> str:
        """Format retrieved code chunks into compact CodeCache TOON locators."""
        if not chunks:
            return ""
        
        # Emits one <file>:<start_line>-<end_line> locator line per chunk
        lines = []
        for c in chunks:
            try:
                rel_path = os.path.relpath(c.file_path) if os.path.isabs(c.file_path) else c.file_path
            except ValueError:
                # If on different drive (e.g. C: tempdir vs D: workspace)
                rel_path = c.file_path
            lines.append(f"{rel_path}:{c.start_line}-{c.end_line} ({c.symbol_type} {c.symbol_name})")
        return "\n".join(lines)
