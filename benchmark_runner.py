import time
from brain.inference.cpu_runtime import CPURuntimeAdapter
from brain.inference.interface import ModelConfig
from brain.inference.benchmark import BrainBenchmark

adapter = CPURuntimeAdapter()
adapter.load(ModelConfig(model_name="SHALINI-CPU-V1", max_tokens=128))

prompts = [
    "Who are you?",
    "What is your identity and primary mission?",
    "What is the current time and system status?",
    "Explain how TOON structured context works in SHALINI OS.",
    "Write a python script to parse logs."
]

res = BrainBenchmark.run_inference_benchmark(adapter, prompts)
print("=== SHALINI BRAIN V1 INFERENCE BENCHMARK ===")
print("Runs:", res["num_runs"])
print("Total Tokens Generated:", res["total_tokens_generated"])
print("Total Time (s):", res["total_time_seconds"])
print("Average TPS:", res["average_tokens_per_second"])
print("Process RAM Before:", res["memory_before_mb"], "MB")
print("Process RAM After:", res["memory_after_mb"], "MB")
for d in res["details"]:
    print(f"Prompt: '{d['prompt'][:30]}' -> {d['completion_tokens']} tokens, {d['tokens_per_second']} TPS, {d['latency_seconds']}s")
