"""Model-free Independent Brain Core runtime using existing lifecycle, memory, and reasoning contracts."""
from dataclasses import asdict

from brain.cognition.intent import CommandRegistry
from brain.cognition.planner import ActionSpec, GoalPlanner, GoalSpec
from brain.cognition.response_formatter import DeterministicResponseFormatter
from brain.cognition.skill_registry import SkillRegistry
from brain.cognition.symbolic_engine import Rule, SymbolicEngine
from brain.cognition.task_executor import IndependentTaskExecutor
from brain.cognition.verified_reasoning import ReasoningCore, calculate
from brain.contracts import BrainResponse, ContractError, ErrorInfo, StreamEvent
from brain.contracts.adapters import StrictPermissionAdapter
from brain.contracts.independent import CoreResourceAdapter, ModelFreeConfig
from brain.contracts.lifecycle import LifecycleLimits, SQLiteRequestClaims
from brain.contracts.lifecycle_runtime import ProjectServices, RequestCoordinator
from brain.contracts.memory import ERRORS, MemoryQuery, require_memory_admission
from brain.knowledge.context_store import ContextStore
from brain.knowledge.knowledge_graph import KnowledgeGraph

_INDEPENDENT_ERRORS = ERRORS | {
    "invalid_request",
    "resource_limit",
    "tool_not_authorized",
    "invalid_tool_arguments",
    "tool_execution_failed",
    "file_not_found",
    "stale_target",
    "output_limit",
    "invalid_encoding",
    "file_access_failed",
    "approval_denied",
    "approval_expired",
    "unsafe_target",
    "unsupported_filesystem",
    "commit_outcome_unknown",
    "disk_full",
    "access_denied",
    "filesystem_error",
    "authorization_required",
    "scope_changed",
    "invalid_arguments",
    "internal_error",
    "model_not_configured",
}


class IndependentCore(ReasoningCore):
    """Model-free Brain Core executing deterministic commands, /reason, and /memory without any LLM."""

    def __init__(self, store, model, permissions, *, priority=("recent", "memory"), on_context=None):
        if type(model) is not CoreResourceAdapter:
            raise ContractError("invalid_backend_config")
        super().__init__(store, model, permissions, priority=priority, on_context=on_context)
        self.commands = CommandRegistry()
        self.formatter = DeterministicResponseFormatter()
        self.skills = SkillRegistry()
        self.knowledge = KnowledgeGraph(store.store, store.scope.project, store.scope.owner)
        self.executor = IndependentTaskExecutor()

    def query_symbolic(self, subject: str, predicate: str, expected=True, *, rules=()):
        engine = SymbolicEngine()
        engine.add_facts(self.knowledge.to_symbolic_facts())
        for rule in rules:
            engine.add_rule(rule)
        return engine.query(subject, predicate, expected)

    def plan_goal(self, goal: GoalSpec, actions=()):
        if not actions:
            actions = tuple(
                ActionSpec(s.skill_id, s.skill_id, s.preconditions, s.postconditions, s.ram_budget_mb, bool(s.allowed_tools), s.effect)
                for s in self.skills.list_skills()
            )
        return GoalPlanner(actions).plan(goal)

    def _dispatch_command(self, request) -> BrainResponse:
        self._check(request)
        self.model._check(request)
        parsed = self.commands.parse(request.content)

        if parsed.status == "unsupported":
            text = self.formatter.format_unsupported(parsed.normalized_input, parsed.clarification)
            return BrainResponse(request.metadata, "failed", text, "unverified", error=ErrorInfo("invalid_request"))

        if parsed.status == "ambiguous":
            text = self.formatter.format_ambiguous(parsed.candidates, parsed.clarification)
            return BrainResponse(request.metadata, "failed", text, "unverified", error=ErrorInfo("invalid_request"))

        if parsed.status == "missing_arguments":
            text = self.formatter.format_missing_arguments(parsed.intent, parsed.missing, parsed.clarification)
            return BrainResponse(request.metadata, "failed", text, "unverified", error=ErrorInfo("invalid_request"))

        intent = parsed.intent
        args = parsed.arguments

        if intent == "help":
            registry = getattr(self, "capabilities", None)
            tools = registry.discover(self, request) if registry is not None else ()
            data = {
                "commands": [
                    {"name": s.name, "aliases": list(s.aliases), "required_args": list(s.required_args), "description": s.description}
                    for s in self.commands.specs()
                ],
                "capabilities": list(tools),
            }
            return BrainResponse(request.metadata, "completed", self.formatter.format_success("help", data, verified=True), "verified")

        if intent == "calculate":
            value = calculate(args["expression"])
            return BrainResponse(
                request.metadata,
                "completed",
                self.formatter.format_success("calculate", {"expression": args["expression"], "value": value}, verified=True),
                "verified",
            )

        if intent == "skills":
            data = {
                "skills": [
                    {"skill_id": s.skill_id, "version": s.version, "effect": s.effect, "allowed_tools": list(s.allowed_tools)}
                    for s in self.skills.list_skills()
                ]
            }
            return BrainResponse(request.metadata, "completed", self.formatter.format_success("skills", data, verified=True), "verified")

        if intent == "project_metadata":
            scope = self.store.scope
            registry = getattr(self, "capabilities", None)
            data = {
                "project_id": scope.project,
                "user_id": scope.owner,
                "session_id": scope.session,
                "mode": "model_free",
                "profile": self.model.governor.profile.name,
                "capabilities_attached": registry is not None,
            }
            return BrainResponse(request.metadata, "completed", self.formatter.format_success("project_metadata", data, verified=True), "verified")

        if intent == "inspect_project":
            result = self.executor.execute_inspect_and_save(
                self, request, args["path"], save_summary_path=args.get("save_summary_path")
            )
            return BrainResponse(request.metadata, "completed", self.formatter.format_success("inspect_project", result, verified=True), "verified")

        if intent in ("file_metadata", "list_directory"):
            registry = getattr(self, "capabilities", None)
            if registry is None:
                raise ContractError("tool_not_authorized")
            result = registry.execute(self, request, intent, {"path": args["path"]})
            return BrainResponse(request.metadata, "completed", self.formatter.format_success(intent, result, verified=True), "verified")

        if intent == "memory_lookup":
            check = lambda: self._check(request)
            hits = [asdict(x) for x in self.store.search(request, MemoryQuery(args["query"]), check)]
            return BrainResponse(
                request.metadata,
                "completed",
                self.formatter.format_success("memory_lookup", {"query": args["query"], "matches": hits}, verified=False),
                "unverified",
            )

        raise ContractError("invalid_request")

    def stream(self, request):
        require_memory_admission(request)
        if request.content.startswith("/memory ") or request.content.startswith("/reason "):
            yield from super().stream(request)
            return
        yield StreamEvent(request.metadata, 0, "started")
        try:
            response = self._dispatch_command(request)
        except Exception as exc:
            code = exc.code if isinstance(exc, ContractError) and exc.code in _INDEPENDENT_ERRORS else "backend_failure"
            status = code if code in ("cancelled", "deadline_exceeded") else "failed"
            text = self.formatter.format_error(code)
            response = BrainResponse(request.metadata, status, text, "unverified", error=ErrorInfo(code))
        kind = response.status if response.status in ("completed", "cancelled", "deadline_exceeded") else "failed"
        yield StreamEvent(request.metadata, 1, kind, response=response)


def independent_runtime(
    config: ModelFreeConfig,
    store: ContextStore,
    claims: SQLiteRequestClaims,
    permissions: StrictPermissionAdapter,
    *,
    governor=None,
    on_context=None,
    capabilities=None,
):
    """Build a genuine model-free Brain Core runtime without loading any neural model or registry."""
    if type(config) is not ModelFreeConfig:
        raise ContractError("invalid_backend_config")
    adapter = CoreResourceAdapter(governor=governor, clock=permissions.clock, profile_name=config.profile_name)
    service = IndependentCore(store, adapter, permissions, on_context=on_context)
    if capabilities is not None:
        from tools.capabilities import CapabilityRegistry

        if type(capabilities) is not CapabilityRegistry:
            raise ContractError("invalid_tool_arguments")
        service.capabilities = capabilities
    runtime = RequestCoordinator(
        {store.scope.project: ProjectServices(core=service)},
        claims,
        permissions.clock,
        LifecycleLimits(
            active_requests=1,
            pending_requests=config.pending_requests,
            model_generations=1,
            buffered_events=config.buffered_events,
            context_tokens=config.context_tokens,
        ),
    )
    return runtime, service
