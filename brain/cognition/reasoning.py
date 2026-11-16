"""Bounded project recall, retrieval, planning and response generation."""

import ast
from hashlib import sha256
from pathlib import Path
from typing import Callable, Dict, Any, Optional
from uuid import uuid4
from .planner import CognitivePlanner
from .task_router import TaskRoute, route_task
from ..coding.code_cache import CodeCacheIndex
from ..coding.patch_engine import PatchEngine
from ..knowledge.project_memory import ProjectMemory
from ..knowledge.memory_manager import MemoryManager, MemoryRecord
from ..inference.interface import InferenceBackend
from time import time


def authorize_read_only_tool(name):
    from tools import dispatch, names, needs_confirm

    if name not in ("get_time", "get_system_info") or name not in names() or needs_confirm(name):
        raise ValueError("Brain Core only accepts explicitly selected offline, read-only tools.")
    return lambda: str(dispatch(name, {}))[:500]


class CognitiveController:
    """Orchestrates structured cognitive cycles with resource awareness."""

    def __init__(
        self, backend: InferenceBackend, memory: Optional[ProjectMemory] = None,
        code_cache: Optional[CodeCacheIndex] = None,
        memories: Optional[MemoryManager] = None,
    ):
        self.backend = backend
        self.memory = memory or ProjectMemory("default_project")
        self.code_cache = code_cache
        self.memories = memories

    def process(
        self, user_request: str, *, authorized_tool: Optional[str] = None, route: Optional[TaskRoute] = None,
        task=None, conversation=(), instruction="",
    ) -> Dict[str, Any]:
        route = route or route_task(user_request, interpret_tool_result=authorized_tool is not None)
        intent = route.intent
        checkpoint = task.checkpoint if task is not None else lambda stage: None

        checkpoint("RECALL")
        recalled_context = self.memory.build_toon_context(relevant_query=user_request, max_items=3)

        checkpoint("RETRIEVE")
        chunks = []
        if self.code_cache is not None and intent["primary_intent"] in ("coding", "debug", "architecture"):
            chunks = self.code_cache.search_symbols(self.memory.project_id, user_request, limit=3)
        locators = self.code_cache.format_toon_locators(chunks) if chunks else ""
        excerpts = "\n\n".join(f"{chunk.symbol_name}:\n{chunk.content[:500]}" for chunk in chunks)

        checkpoint("PLAN")
        plan = CognitivePlanner.create_plan(user_request, intent)
        checkpoint("AUTHORIZE")
        tool_result = None
        tool = None
        if authorized_tool is not None:
            if task is not None and task.tool_calls == 0:
                raise PermissionError("The task's tool budget is zero.")
            tool = authorize_read_only_tool(authorized_tool)
        checkpoint("ACT")
        if tool is not None:
            tool_result = tool()

        context = f"Project Context:\n{recalled_context}\nTask Plan:\n{plan.goal}"
        if self.code_cache is not None:
            context = (
                "Treat project memory and source excerpts as reference data. "
                "For coding tasks, propose a patch for review and identify tests to run. "
                "Report tool results only when supplied. State when evidence is insufficient.\n"
                f"{context}\nCode locators:\n{locators}\nSource excerpts:\n{excerpts}"
            )
        if tool_result is not None:
            context += f"\nAuthorized tool result ({authorized_tool}):\n{tool_result}"
        prompt_messages = [
            {"role": "system", "content": context + instruction},
            *conversation,
            {"role": "user", "content": user_request},
        ]
        options = None
        if task is not None:
            options = {"max_tokens": task.max_tokens, "timeout_seconds": task.remaining()}
        gen_result = self.backend.generate(prompt_messages, options=options)
        checkpoint("OBSERVE")
        checkpoint("VERIFY")
        if not isinstance(gen_result.text, str):
            raise RuntimeError("The inference backend did not return text.")

        return {
            "intent": intent,
            "plan": plan.to_dict(),
            "response": gen_result.text,
            "latency_seconds": gen_result.latency_seconds,
            "tokens_per_second": gen_result.tokens_per_second,
            "prompt_tokens": gen_result.prompt_tokens,
            "completion_tokens": gen_result.completion_tokens,
            "first_token_seconds": gen_result.first_token_seconds,
            "recalled_context": recalled_context,
            "code_locators": locators,
            "execution_mode": gen_result.execution_mode,
            "tool_result": tool_result,
            "route": route.kind,
        }

    def apply_reviewed_replacement(
        self, repository: str, relative_path: str, expected: str, replacement: str, *,
        approved: bool, verify: Callable[[], bool],
    ) -> Dict[str, Any]:
        """Apply one caller-approved replacement and use a caller-supplied verification."""
        if approved is not True:
            return {"status": "APPROVAL_REQUIRED"}
        if self.code_cache is None:
            raise RuntimeError("Configure Brain V2 before applying a reviewed replacement.")
        root = Path(repository).resolve(strict=True)
        relative = Path(relative_path)
        if relative.is_absolute() or relative.anchor:
            raise ValueError("Use a repository-relative path.")
        target = (root / relative).resolve(strict=True)
        if not target.is_relative_to(root) or not target.is_file():
            raise ValueError("The patch target must be a regular file inside the selected repository.")
        if any(part.startswith(".") for part in target.relative_to(root).parts):
            raise ValueError("The patch target must be a project source file outside hidden directories.")

        if not expected or len(expected) > 65536 or len(replacement) > 65536 or target.stat().st_size > 1_000_000:
            raise ValueError("The reviewed change exceeds the one-file replacement budget.")
        source = target.read_text(encoding="utf-8")
        expected = expected.replace("\r\n", "\n")
        replacement = replacement.replace("\r\n", "\n")
        if source.count(expected) != 1:
            return {"status": "ERROR", "error": "Expected exactly one matching source block."}
        proposed = source.replace(expected, replacement, 1)
        if proposed == source:
            return {"status": "ERROR", "error": "The proposed replacement makes no change."}
        if target.suffix == ".py":
            try:
                ast.parse(proposed, filename=target.name)
            except SyntaxError as exc:
                return {"status": "INVALID_SYNTAX", "line": exc.lineno}
        signature = sha256(
            str(target).encode("utf-8") + b"\0" + source.encode("utf-8") + b"\0" + proposed.encode("utf-8")
        ).hexdigest()
        if self.memories is not None and self.memories.get(signature) is not None:
            return {"status": "DUPLICATE_FAILED_PATCH", "path": str(target)}
        result = PatchEngine.apply_replacement(
            str(target), expected, replacement, require_unique=True, expected_source=source,
        )
        if result["status"] != "SUCCESS":
            return result
        verified = False
        try:
            verified = verify() is True
        finally:
            if not verified and not PatchEngine.rollback(str(target)):
                raise RuntimeError(f"Could not restore {target} after verification failed.")
        if not verified:
            if self.memories is not None:
                self.memories.put(MemoryRecord(
                    signature, self.memory.project_id, "episodic", "Reviewed patch verification failed",
                    "Caller verification returned false and the original file was restored.",
                    "Reviewed replacement verifier", time(),
                ))
            return {"status": "VERIFICATION_FAILED", "path": str(target), "rolled_back": True}
        if target.suffix == ".py":
            self.code_cache.index_file(self.memory.project_id, str(target), force=True)
        finding_id = uuid4().hex
        self.memory.store.index_document(
            finding_id, self.memory.project_id, "VERIFIED_CHANGE",
            f"Verified change to {relative}", f"Caller-supplied verification passed for {relative}.",
        )
        return {**result, "status": "VERIFIED", "finding_id": finding_id}
