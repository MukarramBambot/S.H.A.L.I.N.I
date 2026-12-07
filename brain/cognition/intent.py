"""SHALINI Brain — Deterministic Intent Classifier & Versioned Command Grammar."""

from dataclasses import dataclass
import re
from typing import Any, Dict, Tuple

INTENT_CODING = "coding"
INTENT_RESEARCH = "research"
INTENT_DEBUG = "debug"
INTENT_CHAT = "chat"
INTENT_ARCHITECTURE = "architecture"

COMMAND_CONTRACT_VERSION = "shalini.intent/1"

_ARITHMETIC_RE = re.compile(
    r"^\s*([+-]?\d{1,24}(?:\.\d{1,12})?\s*[+\-*/]\s*[+-]?\d{1,24}(?:\.\d{1,12})?)\s*$",
    re.ASCII,
)


class IntentClassifier:
    """Deterministic, fast heuristic intent classifier with optional LLM fallback."""

    CODING_KEYWORDS = ["def ", "class ", "function", "write code", "implement", "refactor", "bug", "script", "python", "fix"]
    RESEARCH_KEYWORDS = ["search", "find", "latest", "lookup", "compare", "research", "documentation", "papers", "benchmark"]
    DEBUG_KEYWORDS = ["traceback", "error", "exception", "failed", "crash", "bug", "syntaxerror"]

    @classmethod
    def classify(cls, user_text: str) -> Dict[str, Any]:
        text_lower = user_text.lower().strip()

        if any(w in text_lower for w in cls.DEBUG_KEYWORDS):
            return {"primary_intent": INTENT_DEBUG, "confidence": 0.9, "needs_code_tools": True, "needs_research": False}

        if any(w in text_lower for w in cls.CODING_KEYWORDS):
            return {"primary_intent": INTENT_CODING, "confidence": 0.85, "needs_code_tools": True, "needs_research": False}

        if any(w in text_lower for w in cls.RESEARCH_KEYWORDS):
            return {"primary_intent": INTENT_RESEARCH, "confidence": 0.85, "needs_code_tools": False, "needs_research": True}

        return {"primary_intent": INTENT_CHAT, "confidence": 0.95, "needs_code_tools": False, "needs_research": False}


@dataclass(frozen=True)
class CommandSpec:
    """Immutable specification of a deterministic, model-free command intent."""

    name: str
    aliases: Tuple[str, ...]
    required_args: Tuple[str, ...]
    optional_args: Tuple[str, ...]
    description: str
    mutates: bool = False


@dataclass(frozen=True)
class ParsedIntent:
    """Canonical versioned result from deterministic command parsing."""

    version: str
    status: str  # matched | missing_arguments | ambiguous | unsupported
    intent: str | None
    arguments: Dict[str, Any]
    missing: Tuple[str, ...] = ()
    candidates: Tuple[str, ...] = ()
    normalized_input: str = ""
    clarification: str = ""


DEFAULT_SPECS: Tuple[CommandSpec, ...] = (
    CommandSpec("help", ("help", "capabilities", "commands", "what can you do", "list capabilities"), (), (), "List supported deterministic commands and discovered capabilities."),
    CommandSpec("calculate", ("calculate", "calc", "compute"), ("expression",), (), "Evaluate exact rational binary arithmetic."),
    CommandSpec("project_metadata", ("project info", "project metadata", "project status", "status"), (), (), "Inspect current project scope metadata."),
    CommandSpec("skills", ("skills", "list skills"), (), (), "List reviewed deterministic skills in SkillRegistry."),
    CommandSpec("file_metadata", ("file info", "file metadata", "metadata", "stat"), ("path",), (), "Inspect approved file metadata (requires trusted consent)."),
    CommandSpec("list_directory", ("list directory", "list dir", "ls", "dir"), (), ("path",), "List approved directory entries (requires trusted consent)."),
    CommandSpec("inspect_project", ("inspect my python project", "inspect my project", "inspect project", "analyze project", "inspect repo"), (), ("path",), "Inspect approved Python project via AST and store verified findings."),
    CommandSpec("memory_lookup", ("recall", "search memory", "memory search", "memory lookup"), ("query",), (), "Search explicit scoped project memory."),
)

_AMBIGUOUS_TOKENS = {
    "info": ("project_metadata", "file_metadata"),
    "list": ("help", "list_directory"),
    "memory": ("memory_lookup",),
    "project": ("project_metadata",),
    "file": ("file_metadata",),
}


def normalize_input(raw: str) -> str:
    """Trim the command envelope without rewriting argument whitespace."""
    if not isinstance(raw, str):
        return ""
    return raw.strip()


class CommandRegistry:
    """Deterministic command grammar parser; never grants tool authorization."""

    def __init__(self, specs: Tuple[CommandSpec, ...] = DEFAULT_SPECS):
        self._specs = {s.name: s for s in specs}
        pairs = []
        for s in specs:
            for alias in s.aliases:
                pairs.append((alias.lower(), s.name))
        # Longest alias first so multi-word aliases match before single-word prefixes.
        self._aliases = tuple(sorted(pairs, key=lambda x: (-len(x[0]), x[0])))

    def specs(self) -> Tuple[CommandSpec, ...]:
        return tuple(self._specs[k] for k in sorted(self._specs))

    def parse(self, raw_text: str) -> ParsedIntent:
        norm = normalize_input(raw_text)
        if not norm:
            return ParsedIntent(
                COMMAND_CONTRACT_VERSION, "unsupported", None, {},
                normalized_input=norm,
                clarification="Empty input. Use 'help' to list supported commands.",
            )

        lower = norm.lower()
        # Only exact argument-free aliases may lose sentence punctuation.
        # Paths, expressions, quoted content and parameterized commands retain bytes.
        sentence = lower.rstrip(".!?")
        bare = {alias: name for alias, name in self._aliases
                if not self._specs[name].required_args}
        if sentence != lower and sentence in bare:
            norm = norm[:len(sentence)]
            lower = sentence

        if lower in _AMBIGUOUS_TOKENS:
            cands = _AMBIGUOUS_TOKENS[lower]
            return ParsedIntent(
                COMMAND_CONTRACT_VERSION, "ambiguous", None, {},
                candidates=cands,
                normalized_input=norm,
                clarification=f"Ambiguous command '{norm}'. Specify one of: {', '.join(cands)}.",
            )

        arith = _ARITHMETIC_RE.fullmatch(norm)
        if arith:
            return ParsedIntent(
                COMMAND_CONTRACT_VERSION, "matched", "calculate",
                {"expression": arith.group(1).strip()},
                normalized_input=norm,
            )

        matched_alias = None
        matched_intent = None
        for alias, intent_name in self._aliases:
            if lower == alias or lower.startswith((alias + " ", alias + ",", alias + ":", alias + ";")):
                matched_alias = alias
                matched_intent = intent_name
                break

        if matched_intent is None:
            return ParsedIntent(
                COMMAND_CONTRACT_VERSION, "unsupported", None, {},
                normalized_input=norm,
                clarification="Unsupported command in model-free mode. Use 'help' to see supported commands.",
            )

        spec = self._specs[matched_intent]
        remainder = norm[len(matched_alias):].strip()

        if matched_intent in ("help", "project_metadata", "skills"):
            if remainder:
                return ParsedIntent(
                    COMMAND_CONTRACT_VERSION, "unsupported", None, {},
                    normalized_input=norm,
                    clarification=f"'{matched_alias}' does not accept extra arguments.",
                )
            return ParsedIntent(COMMAND_CONTRACT_VERSION, "matched", matched_intent, {}, normalized_input=norm)

        if matched_intent == "inspect_project":
            clean_rem = remainder.lstrip(",:; ").strip()
            if matched_alias in ("inspect my python project", "inspect my project"):
                reviewed = "identify its functions and classes, save the findings and summarize them."
                if clean_rem and clean_rem.lower() != reviewed:
                    return ParsedIntent(COMMAND_CONTRACT_VERSION, "unsupported", None, {},
                        normalized_input=norm, clarification="Unsupported inspection suffix; use typed inspect project arguments.")
                save_path = "summary.json" if clean_rem else None
                args = {"path": "."}
                if save_path is not None:
                    args["save_summary_path"] = save_path
                return ParsedIntent(COMMAND_CONTRACT_VERSION, "matched", matched_intent, args, normalized_input=norm)
            if " save " in clean_rem:
                p_part, s_part = clean_rem.split(" save ", 1)
                return ParsedIntent(
                    COMMAND_CONTRACT_VERSION, "matched", matched_intent,
                    {"path": p_part.strip("\"'") or ".", "save_summary_path": s_part.strip("\"'")},
                    normalized_input=norm,
                )
            path = clean_rem.strip("\"'") if clean_rem else "."
            return ParsedIntent(
                COMMAND_CONTRACT_VERSION, "matched", matched_intent,
                {"path": path}, normalized_input=norm,
            )

        if matched_intent == "list_directory":
            path = remainder.strip("\"'") if remainder else "."
            return ParsedIntent(
                COMMAND_CONTRACT_VERSION, "matched", matched_intent,
                {"path": path}, normalized_input=norm,
            )

        arg_name = spec.required_args[0]
        if not remainder:
            return ParsedIntent(
                COMMAND_CONTRACT_VERSION, "missing_arguments", matched_intent, {},
                missing=spec.required_args,
                normalized_input=norm,
                clarification=f"Command '{matched_intent}' requires argument '{arg_name}'.",
            )

        val = remainder.strip("\"'") if arg_name == "path" else remainder
        return ParsedIntent(
            COMMAND_CONTRACT_VERSION, "matched", matched_intent,
            {arg_name: val}, normalized_input=norm,
        )
