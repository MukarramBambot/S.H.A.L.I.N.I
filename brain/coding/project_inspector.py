"""Static Python AST project inspection using CapabilityRegistry and bounded caching.

Never imports or executes untrusted project code. All filesystem access goes through
CapabilityRegistry (inheriting NTFS handle pinning, reparse rejection, and consent).
"""
import ast
from collections import OrderedDict
from pathlib import PurePosixPath
from typing import Any, Dict, List, Optional, Tuple


class BoundedASTCache:
    """Kimi-inspired fixed-capacity LRU cache for parsed AST summaries."""

    def __init__(self, max_entries: int = 32):
        if not 1 <= max_entries <= 128:
            raise ValueError("Invalid AST cache capacity.")
        self.max_entries = max_entries
        self._entries: OrderedDict[Tuple[str, str], Dict[str, Any]] = OrderedDict()

    def get(self, rel_path: str, digest: str) -> Optional[Dict[str, Any]]:
        key = (rel_path, digest)
        val = self._entries.get(key)
        if val is not None:
            self._entries.move_to_end(key)
        return val

    def put(self, rel_path: str, digest: str, summary: Dict[str, Any]) -> None:
        key = (rel_path, digest)
        self._entries[key] = summary
        self._entries.move_to_end(key)
        while len(self._entries) > self.max_entries:
            self._entries.popitem(last=False)

    def __len__(self) -> int:
        return len(self._entries)


def _is_main_guard(node: ast.If) -> bool:
    test = node.test
    if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq) and len(test.comparators) == 1:
        left, right = test.left, test.comparators[0]
        if isinstance(left, ast.Name) and left.id == "__name__" and isinstance(right, ast.Constant) and right.value == "__main__":
            return True
    return False


def analyze_python_source(
    rel_path: str,
    source: str,
    digest: str,
    *,
    cache: Optional[BoundedASTCache] = None,
) -> Dict[str, Any]:
    """Single-pass static AST analysis; handles syntax errors without raising."""
    if cache is not None:
        cached = cache.get(rel_path, digest)
        if cached is not None:
            return cached

    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError as exc:
        result = {
            "path": rel_path,
            "sha256": digest,
            "functions": [],
            "classes": [],
            "imports": [],
            "duplicate_imports": [],
            "entry_point": False,
            "total_lines": len(source.splitlines()),
            "syntax_error": {"line": exc.lineno or 0, "msg": exc.msg or "syntax_error"},
        }
        if cache is not None:
            cache.put(rel_path, digest, result)
        return result

    functions: List[Dict[str, Any]] = []
    classes: List[Dict[str, Any]] = []
    seen_imports: List[str] = []
    dup_imports: List[str] = []
    entry_point = False

    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append({
                "name": node.name,
                "args": [a.arg for a in node.args.args],
                "line": node.lineno,
                "end_line": getattr(node, "end_lineno", node.lineno),
            })
        elif isinstance(node, ast.ClassDef):
            methods = [
                {"name": n.name, "line": n.lineno}
                for n in node.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            classes.append({
                "name": node.name,
                "methods": methods,
                "line": node.lineno,
                "end_line": getattr(node, "end_lineno", node.lineno),
            })
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in seen_imports and alias.name not in dup_imports:
                    dup_imports.append(alias.name)
                seen_imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod in seen_imports and mod not in dup_imports:
                dup_imports.append(mod)
            seen_imports.append(mod)
        elif isinstance(node, ast.If) and _is_main_guard(node):
            entry_point = True

    result = {
        "path": rel_path,
        "sha256": digest,
        "functions": functions,
        "classes": classes,
        "imports": sorted(set(seen_imports)),
        "duplicate_imports": sorted(dup_imports),
        "entry_point": entry_point,
        "total_lines": len(source.splitlines()),
        "syntax_error": None,
    }
    if cache is not None:
        cache.put(rel_path, digest, result)
    return result


def build_dependency_graph(modules: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Build local module dependency map and detect static import cycles."""
    by_stem = {PurePosixPath(m["path"]).stem: m["path"] for m in modules}
    edges: Dict[str, List[str]] = {}
    for m in modules:
        stem = PurePosixPath(m["path"]).stem
        deps = []
        for imp in m.get("imports", ()):
            top = imp.split(".")[0]
            if top in by_stem and top != stem and top not in deps:
                deps.append(top)
        edges[stem] = sorted(deps)

    cycles: List[List[str]] = []
    visiting: List[str] = []
    visited = set()

    def dfs(node: str) -> None:
        if node in visiting:
            idx = visiting.index(node)
            cyc = visiting[idx:] + [node]
            if cyc not in cycles and len(cycles) < 8:
                cycles.append(cyc)
            return
        if node in visited:
            return
        visiting.append(node)
        for nxt in edges.get(node, ()):
            dfs(nxt)
        visiting.pop()
        visited.add(node)

    for stem in sorted(edges):
        dfs(stem)

    return {"edges": edges, "cycles": cycles}


def inspect_project_via_capabilities(
    core,
    request,
    rel_dir: str = ".",
    *,
    max_files: int = 16,
    cache: Optional[BoundedASTCache] = None,
) -> Dict[str, Any]:
    """Enumerate and statically inspect approved Python files through CapabilityRegistry."""
    listing = core.capabilities.execute(core, request, "list_directory", {"path": rel_dir})
    entries = listing.get("entries", [])
    py_files = sorted(
        e["name"] for e in entries if e.get("type") == "file" and e.get("name", "").endswith(".py")
    )
    truncated = len(py_files) > max_files
    py_files = py_files[:max_files]

    modules: List[Dict[str, Any]] = []
    for fname in py_files:
        rel_path = fname if rel_dir in ("", ".") else f"{rel_dir.rstrip('/\\\\')}/{fname}"
        read_res = core.capabilities.execute(core, request, "read_text_file", {"path": rel_path})
        modules.append(analyze_python_source(rel_path, read_res["text"], read_res["sha256"], cache=cache))

    deps = build_dependency_graph(modules)
    summary = {
        "directory": rel_dir,
        "recursive": False,
        "file_limit": max_files,
        "truncated": truncated,
        "module_count": len(modules),
        "function_count": sum(len(m["functions"]) for m in modules),
        "class_count": sum(len(m["classes"]) for m in modules),
        "entry_points": [m["path"] for m in modules if m["entry_point"]],
        "duplicate_import_files": [m["path"] for m in modules if m["duplicate_imports"]],
        "syntax_error_files": [m["path"] for m in modules if m["syntax_error"] is not None],
        "dependency_cycles": deps["cycles"],
    }
    return {"summary": summary, "modules": modules, "dependencies": deps["edges"]}
