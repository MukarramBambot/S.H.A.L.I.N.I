"""File tools — list, read, search, and manage files. Stdlib only (no pip)."""

import glob
import os

from .registry import tool


@tool(
    "list_dir",
    "List the files and folders in a directory.",
    {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Folder path; defaults to the current folder."}
        },
    },
    execution="read_only",
)
def list_dir(path="."):
    try:
        entries = sorted(os.listdir(path))
    except Exception as e:
        return f"Couldn't list {path}: {e}"
    if not entries:
        return f"{path} is empty."
    return "\n".join(
        ("[dir]  " if os.path.isdir(os.path.join(path, e)) else "[file] ") + e
        for e in entries
    )


@tool(
    "read_text_file",
    "Read a UTF-8 text file (first ~2000 characters).",
    {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    execution="read_only",
)
def read_text_file(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read(2000)
    except Exception as e:
        return f"Couldn't read {path}: {e}"


@tool(
    "find_files",
    "Find files matching a glob pattern (e.g. *.py) under a root folder.",
    {
        "type": "object",
        "properties": {
            "pattern": {"type": "string", "description": "e.g. '*.py'"},
            "root": {"type": "string", "description": "Folder to search from; defaults to current."},
        },
        "required": ["pattern"],
    },
    execution="read_only",
)
def find_files(pattern, root="."):
    matches = glob.glob(os.path.join(root, "**", pattern), recursive=True)
    if not matches:
        return f"No files matching {pattern} under {root}."
    return "\n".join(matches[:50])


@tool(
    "make_folder",
    "Folder creation is isolated until scoped authorization is supported.",
    {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
)
def make_folder(path):
    # No reviewed, identity-bound directory mutation adapter exists yet.
    return {"status": "authorization_required", "error": "unsupported_authorized_operation",
            "tool": "make_folder"}


@tool(
    "write_text_file",
    "Propose a UTF-8 file write. Execution requires a trusted project scope and fresh consent; "
    "parent folders must already exist.",
    {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Where to write, e.g. 'app/main.py'."},
            "content": {"type": "string", "description": "The full text to write."},
        },
        "required": ["path", "content"],
    },
    execution="strict_write",
)
def write_text_file(path, content, *, context=None, confirm=None):
    """Use the existing strict gate; authority is supplied by trusted Python code.

    The model-visible schema intentionally has neither context nor confirm.
    Missing or JSON-forged authority never reaches a filesystem adapter.
    """
    from .strict_write import WriteContext, execute_strict_write

    if type(context) is not WriteContext or not callable(confirm):
        return {"status": "authorization_required", "error": "authorization_required",
                "tool": "write_text_file"}
    return execute_strict_write({"path": path, "content": content}, context, confirm)


@tool(
    "delete_file",
    "Deletion is isolated until target-bound authorization is supported.",
    {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    confirm=True,
)
def delete_file(path):
    # A bare UI yes is not target/version-bound deletion authority.
    return {"status": "authorization_required", "error": "unsupported_authorized_operation",
            "tool": "delete_file"}
