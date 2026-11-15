"""Run a sequential CPU matrix against one local GGUF model."""

import argparse
import json
from pathlib import Path
import platform

from .benchmark import BrainBenchmark
from .interface import ModelConfig
from .llama_backend import LlamaBackend
from .model_manager import GGUFModelManager


PROMPTS = [
    "Write a Python function to return a list of unique items while preserving their original order.",
    "Explain how a Python dictionary counts how many times each string occurs in a list. Include an example.",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("server", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--threads", nargs="+", type=int, default=[1, 2, 4, 6])
    parser.add_argument("--contexts", nargs="+", type=int, default=[1024, 2048])
    args = parser.parse_args()
    model = GGUFModelManager.validate_for_inference(args.model, args.sha256)
    backend = LlamaBackend(str(args.server.resolve()))
    runs = []
    for context in args.contexts:
        for threads in args.threads:
            config = ModelConfig(
                model.filename, str(args.model.resolve()), context_window=context,
                max_tokens=128, stop_sequences=[], extra_params={"n_threads": threads},
            )
            try:
                backend.load(config)
                result = BrainBenchmark.run_native_benchmark(backend, PROMPTS)
            finally:
                backend.unload()
            try:
                backend.load(config)
                reload_seconds = backend.load_seconds
            finally:
                backend.unload()
            runs.append({
                "threads": threads, "context": context,
                "reload_seconds": reload_seconds, **result,
            })
    print(json.dumps({"system": platform.platform(), "model": model.filename, "runs": runs}, indent=2))


if __name__ == "__main__":
    main()
