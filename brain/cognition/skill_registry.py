"""Reviewed, static registry of deterministic verified skills.

Memory-retrieved or user-proposed procedures are never auto-registered as executable skills.
"""
from dataclasses import dataclass
from typing import Dict, Tuple

from brain.contracts.api import ContractError

SKILL_VERSION = "shalini.skill/1"


@dataclass(frozen=True)
class SkillSpec:
    """Immutable specification of a reviewed deterministic skill."""

    skill_id: str
    version: str
    description: str
    input_schema: Tuple[str, ...]
    preconditions: Tuple[str, ...]
    postconditions: Tuple[str, ...]
    allowed_tools: Tuple[str, ...]
    effect: str  # read | write
    ram_budget_mb: int
    max_steps: int
    failure_policy: str
    verification_procedure: str
    trusted_builtin: bool = True

    def __post_init__(self):
        if (
            self.version != SKILL_VERSION
            or not self.skill_id
            or self.effect not in ("read", "write")
            or not 1 <= self.max_steps <= 4
            or self.ram_budget_mb < 0
        ):
            raise ContractError("invalid_tool_arguments")


@dataclass(frozen=True)
class UntrustedSkillProposal:
    """Advisory procedure recalled from memory; cannot be executed directly."""

    skill_id: str
    description: str
    source: str
    executable: bool = False


BUILTIN_SKILLS: Tuple[SkillSpec, ...] = (
    SkillSpec(
        "calc_rational", SKILL_VERSION, "Evaluate exact rational arithmetic.",
        ("expression",), ("valid_expression",), ("exact_fraction_result",),
        (), "read", 16, 1, "fail_closed", "rational_arithmetic",
    ),
    SkillSpec(
        "inspect_facts", SKILL_VERSION, "Query symbolic engine facts and provenance.",
        ("subject", "predicate"), ("facts_loaded",), ("truth_state_classified",),
        (), "read", 16, 1, "fail_closed", "structured_check",
    ),
    SkillSpec(
        "find_python_symbols", SKILL_VERSION, "Locate Python definitions via AST in approved text.",
        ("path",), ("authorized_read",), ("symbol_list_returned",),
        ("read_text_file",), "read", 32, 2, "fail_closed", "structured_check",
    ),
    SkillSpec(
        "summarize_metadata", SKILL_VERSION, "Inspect approved file metadata.",
        ("path",), ("authorized_read",), ("metadata_returned",),
        ("file_metadata",), "read", 32, 1, "fail_closed", "structured_check",
    ),
    SkillSpec(
        "retrieve_memory", SKILL_VERSION, "Retrieve scoped explicit memory records.",
        ("query",), ("memory_scope_valid",), ("records_retrieved",),
        (), "read", 32, 1, "fail_closed", "source_match",
    ),
    SkillSpec(
        "list_project_dir", SKILL_VERSION, "Enumerate an authorized project directory.",
        ("path",), ("authorized_read",), ("directory_entries_returned",),
        ("list_directory",), "read", 32, 1, "fail_closed", "structured_check",
    ),
)


class SkillRegistry:
    """Trusted static skill catalog; rejects untrusted or memory-injected skills."""

    def __init__(self, skills: Tuple[SkillSpec, ...] = BUILTIN_SKILLS):
        self._skills: Dict[str, SkillSpec] = {}
        for s in skills:
            self.register(s)

    def register(self, spec: SkillSpec) -> None:
        if type(spec) is not SkillSpec or not spec.trusted_builtin:
            raise ContractError("tool_not_authorized")
        if spec.skill_id in self._skills:
            raise ContractError("invalid_tool_arguments")
        self._skills[spec.skill_id] = spec

    def get(self, skill_id: str) -> SkillSpec:
        if type(skill_id) is not str or skill_id not in self._skills:
            raise ContractError("tool_not_authorized")
        return self._skills[skill_id]

    def list_skills(self) -> Tuple[SkillSpec, ...]:
        return tuple(self._skills[k] for k in sorted(self._skills))

    @staticmethod
    def propose_from_memory(skill_id: str, description: str, source: str = "memory") -> UntrustedSkillProposal:
        return UntrustedSkillProposal(skill_id=skill_id, description=description, source=source, executable=False)
