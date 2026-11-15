"""SHALINI Brain V1 — Benchmark suite for token generation and memory."""

import time
from typing import Dict, Any, List
from .interface import InferenceBackend, ModelConfig
from ..resources.monitor import ResourceMonitor


class BrainBenchmark:
    @classmethod
    def run_native_benchmark(cls, backend: InferenceBackend, test_prompts: List[str]) -> Dict[str, Any]:
        """Measure a running native backend and its child process."""
        health = backend.health()
        if health["execution_mode"] != "GGUF_NEURAL" or not health.get("pid"):
            raise ValueError("Native benchmark requires a loaded llama-server process.")
        monitor = ResourceMonitor(health["pid"])
        before = monitor.snapshot()
        runs = []
        for prompt in test_prompts:
            result = backend.generate([{"role": "user", "content": prompt}], options={
                "max_tokens": 128,
                "temperature": 0.0,
                "cache_prompt": False,
            })
            if result.execution_mode != "GGUF_NEURAL":
                raise RuntimeError("Native benchmark received a result from another execution mode.")
            runs.append({
                "first_token_seconds": result.first_token_seconds,
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "prompt_tokens_per_second": result.prompt_tokens_per_second,
                "generation_tokens_per_second": result.tokens_per_second,
                "resources": monitor.snapshot(),
            })
        return {"load_seconds": health["load_seconds"], "resources_before": before, "runs": runs}

    @classmethod
    def run_inference_benchmark(cls, backend: InferenceBackend, test_prompts: List[str]) -> Dict[str, Any]:
        monitor = ResourceMonitor()
        mem_before = monitor.snapshot()["process_ram_mb"]

        total_tokens = 0
        total_time = 0.0
        results = []

        for p in test_prompts:
            t0 = time.time()
            res = backend.generate([{"role": "user", "content": p}], options={"max_tokens": 128})
            dt = time.time() - t0
            total_time += dt
            total_tokens += res.completion_tokens
            results.append({
                "prompt": p,
                "latency_seconds": round(dt, 4),
                "completion_tokens": res.completion_tokens,
                "tokens_per_second": res.tokens_per_second,
            })

        mem_after = monitor.snapshot()["process_ram_mb"]
        avg_tps = round(total_tokens / max(0.001, total_time), 2)

        return {
            "num_runs": len(test_prompts),
            "total_tokens_generated": total_tokens,
            "total_time_seconds": round(total_time, 4),
            "average_tokens_per_second": avg_tps,
            "memory_before_mb": mem_before,
            "memory_after_mb": mem_after,
            "memory_delta_mb": round(mem_after - mem_before, 2),
            "details": results,
        }
