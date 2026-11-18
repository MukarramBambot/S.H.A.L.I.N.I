"""Deterministic contract doubles; never load weights or call a provider."""

from brain.inference.interface import GenerationResult, InferenceBackend, ModelConfig
from brain.contracts.api import ContractError


class FakeClock:
    def __init__(self, value=100.0):
        self.value = value

    def now(self):
        return self.value


class FakeMonitor:
    def snapshot(self):
        return {"available": True, "process_ram_mb": 64, "system_available_ram_mb": 4096}


class FakeBudget:
    def __init__(self, clock):
        self.clock, self.calls, self.failure = clock, 0, None
        self.context_tokens = 128

    def check(self, request):
        self.calls += 1
        request.remaining(self.clock)
        if self.failure:
            raise ContractError(self.failure)


class FakeInference(InferenceBackend):
    def __init__(self, selected="t1"):
        self.selected = selected
        self.kind = {"t1": "shalini_t1", "qwen": "llama_server"}[selected]
        self.mode = {"t1": "RESEARCH_TRANSFORMER", "qwen": "GGUF_NEURAL"}[selected]
        self.config = ModelConfig("fixture", context_window=128, max_tokens=16)
        self.calls, self.cancels, self.closed, self.options = 0, 0, False, None
        self.fallback, self.exception, self.on_generate = False, None, None

    def load(self, model_config):
        raise AssertionError("Contract adapter must not implicitly load a model")

    def generate(self, messages, options=None):
        self.calls += 1
        self.options = options
        if self.on_generate:
            self.on_generate()
        if self.exception:
            raise self.exception
        return GenerationResult("fixture output", 1, 2, 3, .1, 20, self.mode,
                                actual_backend=self.kind, fallback_used=self.fallback)

    def stream(self, messages, options=None):
        self.options = options
        try:
            yield "first"
            yield "second"
        finally:
            self.closed = True

    def cancel(self):
        self.cancels += 1

    def unload(self):
        raise AssertionError("Model manager owns unload")

    def health(self):
        return {"loaded": True, "backend_type": self.kind, "execution_mode": self.mode}


class FakeMemory:
    def __init__(self):
        self.records = {}

    def get(self, project_id, memory_id):
        return self.records.get((project_id, memory_id))

    def search(self, project_id, query, limit=5):
        return [{"content": r.content} for (p, _), r in self.records.items()
                if p == project_id and query in r.content][:limit]

    def put(self, record):
        self.records[record.project_id, record.memory_id] = record


class DenyPermissions:
    def authorize_and_execute(self, call, request):
        from brain.contracts.api import ErrorInfo, ToolResult

        return ToolResult("authorization_required", error=ErrorInfo("authorization_required"))
