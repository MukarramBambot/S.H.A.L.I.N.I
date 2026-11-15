"""SHALINI Brain V2 — Incremental CodeCache Engine.
Parses codebases into semantic units (functions, classes, methods) with AST,
indexes them in SQLite with FTS5, and formats compact TOON line locators
(file:start_line-end_line) for token-budgeted agent retrieval.
"""

from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional
import os
import ast
import hashlib
import time
import sqlite3

from ..knowledge.sqlite_store import BrainSQLiteStore
from ..knowledge.toon_codec import TOONCodec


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
            conn.commit()

    def index_file(self, project_id: str, file_path: str, force: bool = False) -> List[CodeChunk]:
        """Index or update a single file using AST parsing."""
        if not os.path.exists(file_path):
            return []

        norm_path = os.path.abspath(file_path)
        mtime = os.path.getmtime(norm_path)

        # Check freshness
        if not force:
            with self.store._get_connection() as conn:
                row = conn.execute("""
                    SELECT file_mtime FROM code_chunks 
                    WHERE project_id = ? AND file_path = ? LIMIT 1
                """, (project_id, norm_path)).fetchone()
                if row and abs(row["file_mtime"] - mtime) < 1e-4:
                    # File is already fresh
                    return []

        chunks = self._parse_file(project_id, norm_path, mtime)
        self._save_chunks(project_id, norm_path, chunks)
        return chunks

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

    def _parse_file(self, project_id: str, file_path: str, mtime: float) -> List[CodeChunk]:
        file_key = hashlib.sha256(f"{project_id}\0{file_path}".encode()).hexdigest()[:24]
        chunks = []
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                code_text = f.read()
            lines = code_text.splitlines()
            tree = ast.parse(code_text, filename=file_path)
        except Exception:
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

    def _save_chunks(self, project_id: str, file_path: str, chunks: List[CodeChunk]):
        now = time.time()
        with self.store._get_connection() as conn:
            fts_table = self.store.fts_table
            conn.execute(f"""
                DELETE FROM {fts_table}
                WHERE project_id = ? AND entity_type = 'CODE_CHUNK' AND entity_id IN (
                    SELECT chunk_id FROM code_chunks WHERE project_id = ? AND file_path = ?
                )
            """, (project_id, project_id, file_path))
            conn.execute("DELETE FROM code_chunks WHERE project_id = ? AND file_path = ?", (project_id, file_path))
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

    def search_symbols(self, project_id: str, query: str, limit: int = 5) -> List[CodeChunk]:
        """Search code chunks by symbol name or keyword."""
        with self.store._get_connection() as conn:
            # 1. Exact or prefix match on symbol_name
            cursor = conn.execute("""
                SELECT * FROM code_chunks 
                WHERE project_id = ? AND symbol_name LIKE ?
                ORDER BY length(symbol_name) ASC LIMIT ?
            """, (project_id, f"%{query}%", limit))
            rows = cursor.fetchall()
            if rows:
                return [CodeChunk(**{k: r[k] for k in r.keys() if k != "updated_at"}) for r in rows]

            # 2. Fallback to FTS5 search
            fts_hits = self.store.search_fts(query=query, project_id=project_id, limit=limit, entity_type="CODE_CHUNK")
            results = []
            for hit in fts_hits:
                if hit.get("entity_type") == "CODE_CHUNK":
                    row = conn.execute(
                        "SELECT * FROM code_chunks WHERE chunk_id = ? AND project_id = ?",
                        (hit["entity_id"], project_id),
                    ).fetchone()
                    if row:
                        results.append(CodeChunk(**{k: row[k] for k in row.keys() if k != "updated_at"}))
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
