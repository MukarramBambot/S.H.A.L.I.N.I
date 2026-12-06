"""Model-free execution contract and resource-only adapter for Independent Brain Core V1."""
from dataclasses import dataclass
from enum import Enum

from brain.contracts.adapters import MonotonicClock
from brain.contracts.api import Clock, ContractError
from brain.contracts.model_backend import BackendHealth, HealthState
from brain.resources.budget import BudgetExceededError, ResourceBudget
from brain.resources.profiles import get_profile

VERSION = "shalini.independent/1"


class OptionalNeuralStatus(str, Enum):
    """Explicit provider states distinguishing model-free operation from optional neural inference."""

    NO_MODEL_CONFIGURED = "no_model_configured"
    MODEL_AVAILABLE = "model_available"
    MODEL_LOADING = "model_loading"
    MODEL_READY = "model_ready"
    MODEL_UNAVAILABLE = "model_unavailable"
    MODEL_FAILED = "model_failed"
    MODEL_CANCELLED = "model_cancelled"
    RESOURCE_DENIED = "resource_denied"


def classify_neural_status(manager=None, *, available: bool = False, cancelled: bool = False, resource_denied: bool = False) -> OptionalNeuralStatus:
    if resource_denied:
        return OptionalNeuralStatus.RESOURCE_DENIED
    if cancelled:
        return OptionalNeuralStatus.MODEL_CANCELLED
    if manager is None:
        return OptionalNeuralStatus.MODEL_AVAILABLE if available else OptionalNeuralStatus.NO_MODEL_CONFIGURED
    health = manager.health()
    if not health.resources_available:
        return OptionalNeuralStatus.RESOURCE_DENIED
    if health.last_error:
        return OptionalNeuralStatus.MODEL_FAILED
    if health.state == HealthState.INITIALIZING:
        return OptionalNeuralStatus.MODEL_LOADING
    if health.state == HealthState.READY:
        return OptionalNeuralStatus.MODEL_READY
    return OptionalNeuralStatus.MODEL_UNAVAILABLE


@dataclass(frozen=True)
class ModelFreeConfig:
    """Validated configuration for model-free Core execution without neural weights."""

    project_id: str = "shalini_default"
    profile_name: str = "CORE-ONLY"
    pending_requests: int = 4
    buffered_events: int = 32
    context_tokens: int = 1024

    def __post_init__(self):
        if type(self.project_id) is not str or not self.project_id.strip():
            raise ContractError("invalid_backend_config")
        if type(self.profile_name) is not str or not self.profile_name.strip():
            raise ContractError("invalid_backend_config")
        if type(self.pending_requests) is not int or not 1 <= self.pending_requests <= 16:
            raise ContractError("invalid_backend_config")
        if type(self.buffered_events) is not int or not 8 <= self.buffered_events <= 256:
            raise ContractError("invalid_backend_config")
        if type(self.context_tokens) is not int or not 128 <= self.context_tokens <= 4096:
            raise ContractError("invalid_backend_config")


class CoreResourceAdapter:
    """Resource and deadline guard for model-free Core operation; never loads any model."""

    def __init__(self, governor: ResourceBudget | None = None, clock: Clock | None = None, *, profile_name: str = "CORE-ONLY"):
        self.clock = clock or MonotonicClock()
        self.governor = governor or ResourceBudget(get_profile(profile_name))
        self._health = BackendHealth(state=HealthState.READY, resources_available=True)

    def _check(self, request):
        request.remaining(self.clock)
        try:
            stats = self.governor.monitor.snapshot()
            if not stats.get("available"):
                raise ContractError("resource_limit")
            self.governor.admit_core()
        except ContractError:
            self._health = BackendHealth(state=self._health.state, resources_available=False)
            raise
        except BudgetExceededError as exc:
            self._health = BackendHealth(state=self._health.state, resources_available=False)
            raise ContractError("resource_limit") from exc
        except Exception as exc:
            self._health = BackendHealth(state=self._health.state, resources_available=False)
            raise ContractError("resource_limit") from exc
        self._health = BackendHealth(state=self._health.state, resources_available=True)

    def neural_status(self) -> OptionalNeuralStatus:
        if not self._health.resources_available:
            return OptionalNeuralStatus.RESOURCE_DENIED
        return OptionalNeuralStatus.NO_MODEL_CONFIGURED

    def stream(self, request, messages):
        raise ContractError("model_not_configured")

    def cancel(self, request):
        return None

    def close(self) -> BackendHealth:
        self._health = BackendHealth(state=HealthState.STOPPED, loaded=False, resources_available=self._health.resources_available)
        return self._health
