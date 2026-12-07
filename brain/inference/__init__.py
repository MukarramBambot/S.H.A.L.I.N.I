"""Inference exports are lazy so model-free callers need no optional backend."""
from importlib import import_module

_EXPORTS = {
    'InferenceBackend': 'interface', 'ModelConfig': 'interface',
    'GenerationResult': 'interface', 'ExecutionMode': 'interface',
    'CPURuntimeAdapter': 'cpu_runtime', 'BrainBenchmark': 'benchmark',
    'GGUFModelManager': 'model_manager', 'GGUFMetadata': 'model_manager',
    'LlamaBackend': 'llama_backend', 'LlamaBackendError': 'llama_backend',
}
__all__ = list(_EXPORTS)


def __getattr__(name):
    module = _EXPORTS.get(name)
    if module is None:
        raise AttributeError(name)
    value = getattr(import_module('.' + module, __name__), name)
    globals()[name] = value
    return value
