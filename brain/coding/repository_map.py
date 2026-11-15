"""SHALINI Brain V1 — Repository Code Map using Python AST.
Extracts top-level classes, functions, and symbols without loading full files into context.
"""

from typing import Dict, Any, List
import ast
import os


class RepositoryMapper:
    """Parses Python source files using AST to extract semantic structural outlines."""

    @classmethod
    def analyze_python_file(cls, filepath: str) -> Dict[str, Any]:
        if not os.path.exists(filepath):
            return {"error": "File not found", "path": filepath}

        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                source = f.read()
            tree = ast.parse(source, filename=filepath)

            classes = []
            functions = []
            imports = []

            for node in ast.iter_child_nodes(tree):
                if isinstance(node, ast.ClassDef):
                    methods = [n.name for n in node.body if isinstance(n, ast.FunctionDef)]
                    classes.append({"name": node.name, "methods": methods, "line": node.lineno})
                elif isinstance(node, ast.FunctionDef):
                    args = [a.arg for a in node.args.args]
                    functions.append({"name": node.name, "args": args, "line": node.lineno})
                elif isinstance(node, ast.Import):
                    for n in node.names:
                        imports.append(n.name)
                elif isinstance(node, ast.ImportFrom):
                    imports.append(node.module or "")

            return {
                "path": filepath,
                "classes": classes,
                "functions": functions,
                "imports": list(set(imports)),
                "total_lines": len(source.splitlines()),
            }
        except Exception as e:
            return {"path": filepath, "error": str(e)}

    @classmethod
    def index_directory(cls, dirpath: str, max_files: int = 50) -> List[Dict[str, Any]]:
        results = []
        count = 0
        for root, _, files in os.walk(dirpath):
            if any(ign in root for ign in [".git", "__pycache__", ".venv", "_backup"]):
                continue
            for f in files:
                if f.endswith(".py"):
                    full_p = os.path.join(root, f)
                    results.append(cls.analyze_python_file(full_p))
                    count += 1
                    if count >= max_files:
                        return results
        return results
