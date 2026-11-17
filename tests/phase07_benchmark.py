"""Run bounded Phase 07 benchmarks against local models and a disposable project."""

import argparse
import os
from hashlib import file_digest
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter


PROMPT = "Continue this character sequence: " + "abcd" * 95
APP_PROMPT = "Continue this character sequence: abcd"


def worker(args):
    started = perf_counter()
    import config
    config_seconds = perf_counter() - started
    import psutil
    from brain.core import ShaliniBrainCore
    from brain.knowledge.sqlite_store import BrainSQLiteStore
    from brain.knowledge.project_memory import ProjectMemory
    from brain.knowledge.toon_codec import TOONCodec
    from brain.request import BrainRequest

    imports = perf_counter() - started
    actor = psutil.Process()
    available = psutil.virtual_memory().available
    with TemporaryDirectory() as tmp:
        started = perf_counter()
        store = BrainSQLiteStore(str(Path(tmp) / "benchmark.db"))
        database = perf_counter() - started
        idle_bytes = actor.memory_info().rss
        settings = {"t1_checkpoint": args.t1} if args.mode == "t1" else {
            "model_path": args.gguf, "llama_server": args.llama_server}
        settings["profile_name"] = args.profile
        started = perf_counter()
        core = ShaliniBrainCore("phase07", store=store, **settings)
        startup = perf_counter() - started
        backend = core.backend
        try:
            health = backend.health()
            if not health["loaded"]:
                raise RuntimeError("Benchmark model unavailable.")
            child = psutil.Process(health["pid"]) if health.get("pid") else None
            backend.config.temperature = 0
            mine = actor.cpu_times()
            native = child.cpu_times() if child else None
            started = perf_counter()
            response = core.submit(BrainRequest(APP_PROMPT, "text", "bench", max_tokens=24))
            first_app = perf_counter() - started
            if response.get("generation_status") != "generated":
                raise RuntimeError(str(response))
            runs = []
            for _ in range(args.samples):
                result = backend.generate([{"role": "user", "content": PROMPT}],
                                          {"max_tokens": 24, "temperature": 0, "cache_prompt": False})
                runs.append({"seconds": result.latency_seconds, "first": result.first_token_seconds,
                             "prompt": result.prompt_tokens, "output": result.completion_tokens,
                             "tokens_per_second": result.tokens_per_second, "text": result.text})
            paired = []
            if args.graph_pair and args.mode == "t1":
                compiled = backend._decode
                for index in range(args.samples):
                    pair = {}
                    for variant in (("graph", "eager") if index % 2 else ("eager", "graph")):
                        backend._decode = compiled if variant == "graph" else None
                        compared = backend.generate([{"role": "user", "content": PROMPT}],
                                                    {"max_tokens": 24, "temperature": 0})
                        pair[variant] = {"text": compared.text, "output": compared.completion_tokens,
                                         "first": compared.first_token_seconds,
                                         "tokens_per_second": compared.tokens_per_second}
                    if pair["graph"]["text"] != pair["eager"]["text"] or pair["graph"]["output"] != pair["eager"]["output"]:
                        raise AssertionError("Compiled and eager greedy decoding differ.")
                    paired.append(pair)
                backend._decode = compiled
            wall = perf_counter() - started
            cpu = sum(actor.cpu_times()[:2]) - sum(mine[:2])
            if child:
                cpu += sum(child.cpu_times()[:2]) - sum(native[:2])
            def resources(process):
                memory = process.memory_info()
                return {"rss": memory.rss, "peak": getattr(memory, "peak_wset", memory.rss),
                        "private": getattr(memory, "private", None), "threads": process.num_threads(),
                        "io": process.io_counters()._asdict()}
            usage = {"application": resources(actor), "child": resources(child) if child else None}
            core.memories.save("semantic", "Orchid label", "The Orchid label is jade.", "user_text", verified=True)
            source = Path(tmp) / "orchid.py"
            source.write_text("def orchid(): return 'jade'\n", encoding="utf-8")
            core.code_cache.index_file("phase07", str(source))
            memory = ProjectMemory("phase07", store)
            def time_samples(operation):
                values = []
                for _ in range(12):
                    start = perf_counter()
                    operation()
                    values.append(perf_counter() - start)
                return values
            value = memory.context_data("Orchid")
            retrieval = {
                "fts": time_samples(lambda: store.search_fts("Orchid", "phase07")),
                "toon": time_samples(lambda: TOONCodec.encode(value)),
                "context": time_samples(lambda: memory.build_toon_context("Orchid")),
                "codecache": time_samples(lambda: core.code_cache.search_symbols("phase07", "orchid")),
            }
            stream = backend.stream([{"role": "user", "content": PROMPT}],
                                    {"max_tokens": 24, "temperature": 0})
            try:
                next(stream)
                started = perf_counter()
                backend.cancel()
                try:
                    for _ in stream:
                        pass
                except RuntimeError:
                    cancellation = perf_counter() - started
                else:
                    raise AssertionError("A paused generation did not report cancellation.")
            finally:
                stream.close()
        finally:
            unload = perf_counter()
            core.close()
            unload = perf_counter() - unload
        started = perf_counter()
        reloaded = ShaliniBrainCore("phase07", store=store, **settings)
        try:
            warm_seconds = perf_counter() - started
            warm_model_seconds = reloaded.backend.health().get("load_seconds")
            if not reloaded.backend.health()["loaded"]:
                raise RuntimeError("Warm reload did not produce a ready backend.")
        finally:
            reloaded.close()
        return {"imports_seconds": imports, "config_seconds": config_seconds, "database_seconds": database,
                "core_seconds": startup, "paused_stream_cancel_seconds": cancellation,
                "app_first_seconds": first_app, "model": health, "unload_seconds": unload,
                "warm_core_seconds": warm_seconds, "warm_checkpoint_seconds": warm_model_seconds,
                "before_model_working_set_bytes": idle_bytes,
                "available_bytes": available, "resources": usage, "cpu_percent": 100 * cpu / wall,
                "runs": runs, "memory": retrieval, "graph_pair": paired}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--t1", required=True)
    parser.add_argument("--gguf", required=True)
    parser.add_argument("--llama-server", required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--samples", type=int, choices=range(3, 13), default=5)
    parser.add_argument("--cold-runs", type=int, choices=range(1, 6), default=3)
    parser.add_argument("--profile", default="ECO")
    parser.add_argument("--graph-pair", action="store_true")
    parser.add_argument("--mode", choices=("t1", "qwen"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.mode:
        print(json.dumps(worker(args)))
        return
    import psutil
    from importlib.metadata import version

    if args.output is None:
        parser.error("--output is required")
    battery = psutil.sensors_battery()
    python_startup = []
    for _ in range(3):
        started = perf_counter()
        subprocess.run([sys.executable, "-c", "pass"], timeout=10, check=True)
        python_startup.append(perf_counter() - started)
    metadata = {"platform": platform.platform(), "cpu": platform.processor(),
                "logical_cpus": psutil.cpu_count(), "ram": psutil.virtual_memory().total,
                "on_ac_power": battery.power_plugged if battery else None,
                "python": platform.python_version(), "tensorflow": version("tensorflow"),
                "settings": {"profile": args.profile, "samples": args.samples, "cold_runs": args.cold_runs,
                             "prompt": PROMPT, "app_prompt": APP_PROMPT, "max_new_tokens": 24}}
    metadata["empty_python_startup_seconds"] = python_startup
    metadata["tf_environment"] = {name: os.environ.get(name) for name in (
        "TF_NUM_INTRAOP_THREADS", "TF_NUM_INTEROP_THREADS", "TF_ENABLE_ONEDNN_OPTS")}
    if os.name == "nt":
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            metadata["cpu"] = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        power = subprocess.run(["powercfg", "/getactivescheme"], capture_output=True, text=True, timeout=5)
        metadata["active_power_scheme"] = power.stdout.strip() if power.returncode == 0 else None
    metadata["gguf_bytes"] = Path(args.gguf).stat().st_size
    metadata["llama_version"] = subprocess.run([str(Path(args.llama_server).resolve()), "--version"],
                                               capture_output=True, text=True, timeout=10).stderr.strip()
    for name, path in (("t1", Path(args.t1) / "manifest.json"), ("gguf", args.gguf), ("server", args.llama_server)):
        with open(path, "rb") as file:
            metadata[name + "_sha256"] = file_digest(file, "sha256").hexdigest()
    runs = {}
    forwarded = ["--t1", args.t1, "--gguf", args.gguf, "--llama-server", args.llama_server,
                 "--profile", args.profile, "--samples", str(args.samples)]
    if args.graph_pair:
        forwarded += ["--graph-pair"]
    for mode in ("t1", "qwen"):
        runs[mode] = []
        for _ in range(args.cold_runs):
            started = perf_counter()
            child = subprocess.run([sys.executable, "-X", "utf8", "-m", __spec__.name, *forwarded, "--mode", mode],
                                   capture_output=True, text=True, encoding="utf-8", timeout=120)
            if child.returncode:
                raise RuntimeError(f"{mode} benchmark worker failed:\n{child.stderr}")
            result = json.loads(child.stdout)
            result["process_total_seconds"] = perf_counter() - started
            runs[mode].append(result)
    def summary(values):
        return {"median": statistics.median(values), "min": min(values), "max": max(values), "n": len(values),
                **({"p95": statistics.quantiles(values, n=20, method="inclusive")[-1]} if len(values) >= 20 else {})}
    summaries = {mode: {"startup": summary([r["core_seconds"] for r in entries]),
                        "tokens_per_second": summary([x["tokens_per_second"] for r in entries for x in r["runs"]])}
                 for mode, entries in runs.items()}
    args.output.write_text(json.dumps({"metadata": metadata, "runs": runs, "summary": summaries}, indent=2),
                           encoding="utf-8")


if __name__ == "__main__":
    main()
