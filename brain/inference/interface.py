"""SHALINI Brain V1 — Model-Independent Inference Interface and Data Classes."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Iterator, Literal

# Explicit execution modes distinguishing real neural inference from fallbacks
ExecutionMode = Literal["GGUF_NEURAL", "RESEARCH_TRANSFORMER", "SIMULATED_FALLBACK", "UNAVAILABLE"]


class ContextBudgetError(ValueError):
    """Required prompt and output reservation cannot fit the model."""


@dataclass
class ModelConfig:
    model_name: str
    model_path: Optional[str] = None
    temperature: float = 0.7
    top_p: float = 0.9
    top_k: int = 40
    max_tokens: int = 512
    context_window: int = 2048
    stop_sequences: List[str] = field(default_factory=lambda: ["<|endoftext|>", "</s>", "User:"])
    extra_params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GenerationResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_seconds: float
    tokens_per_second: float
    execution_mode: ExecutionMode = "SIMULATED_FALLBACK"
    finish_reason: str = "stop"
    model_name: str = ""
    first_token_seconds: Optional[float] = None
    prompt_tokens_per_second: Optional[float] = None
    context_variant: int = 0
    requested_backend: str | None = None
    actual_backend: str | None = None
    model_version: str | None = None
    fallback_used: bool = False
    fallback_reason: str | None = None
    generation_status: str = "generated"


class InferenceBackend(ABC):
    """Abstract Base Class for Model Inference Backends."""

    def tokenize(self, text: str) -> list[int]:
        raise NotImplementedError("This backend has no exact tokenizer.")

    def count_tokens(self, text: str) -> int:
        return len(self.tokenize(text))

    def cancel(self):
        """Optional cooperative interruption."""

    def capabilities(self) -> dict:
        exact = type(self).tokenize is not InferenceBackend.tokenize
        return {"exact_tokenization": exact, "streaming": True,
                "cancellation": type(self).cancel is not InferenceBackend.cancel}

    def metrics(self) -> dict:
        return {"load_seconds": self.health().get("load_seconds")}

    @abstractmethod
    def load(self, model_config: ModelConfig) -> bool:
        """Load model weights and allocate runtime resources."""
        pass

    @abstractmethod
    def generate(self, messages: List[Dict[str, str]], options: Optional[Dict[str, Any]] = None) -> GenerationResult:
        """Run non-streaming text generation."""
        pass

    @abstractmethod
    def stream(self, messages: List[Dict[str, str]], options: Optional[Dict[str, Any]] = None) -> Iterator[str]:
        """Stream generated token chunks."""
        pass

    @abstractmethod
    def unload(self) -> bool:
        """Release weights and free memory."""
        pass

    @abstractmethod
    def health(self) -> Dict[str, Any]:
        """Return operational health and loaded state."""
        pass
