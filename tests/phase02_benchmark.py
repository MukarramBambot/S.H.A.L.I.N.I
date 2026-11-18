"""Model-free orchestration microbenchmark; never a physical i3/model benchmark."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import platform
import statistics
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter

import psutil

from brain.contracts import BrainRequest, BrainResponse, ContextLimits, ContractError, ModelSelection, RequestMetadata, StreamEvent
from brain.contracts.adapters import MonotonicClock
from brain.contracts.lifecycle import EventType, LifecycleEvent, LifecycleLimits, RequestLifecycle, RequestState, SQLiteRequestClaims
from brain.contracts.lifecycle_runtime import ProjectServices, RequestCoordinator
from brain.knowledge.sqlite_store import BrainSQLiteStore


def summarize(values):
    data = sorted(values)
    return {"n": len(data), "median_seconds": statistics.median(data), "min_seconds": data[0],
            "p95_seconds": data[min(len(data) - 1, int(.95 * len(data)))]}


class CoreFixture:
    def stream(self, request):
        yield StreamEvent(request.metadata, 0, "started")
        yield StreamEvent(request.metadata, 1, "completed", response=BrainResponse(request.metadata, "completed", str(6 * 7)))

    def cancel(self, request): request.cancellation.cancel()
    def close(self): pass


class CooperativeFixture(CoreFixture):
    def __init__(self): self.entered = Event()
    def stream(self, request):
        self.entered.set()
        request.cancellation.event.wait(3)
        yield from super().stream(request)


def run(samples=30):
    clock = MonotonicClock()
    def request(name, project="dispatch"):
        return BrainRequest(RequestMetadata(name, name, project, "benchmark", "trace-" + name), "calculate 6 * 7",
                            clock.now() + 30, ModelSelection("tools"), ContextLimits(128, 16))
    process = psutil.Process()
    core, cancel = CoreFixture(), CooperativeFixture()
    with TemporaryDirectory() as directory:
        store = BrainSQLiteStore(str(Path(directory) / "benchmark.db"))
        before = process.memory_info()
        limits = LifecycleLimits(active_requests=2, pending_requests=1)
        runtime = RequestCoordinator({"dispatch": ProjectServices(core=core), "cancel": ProjectServices(core=cancel)},
                                     SQLiteRequestClaims(store), clock, limits)
        idle = process.memory_info()
        idle_metrics = runtime.metrics()
        direct, dispatch, cancellation, transitions, events = [], [], [], [], []
        try:
            for index in range(samples):
                req = request("dispatch-" + str(index))
                start = perf_counter(); list(core.stream(req)); direct.append(perf_counter() - start)
                start = perf_counter(); result = runtime.submit(req).result(3); dispatch.append(perf_counter() - start)
                assert result.response.text == "42"
            for index in range(10):
                cancel.entered.clear(); h = runtime.submit(request("cancel-" + str(index), "cancel"))
                assert cancel.entered.wait(3)
                start = perf_counter(); h.cancel(); h.result(3); cancellation.append(perf_counter() - start)
            for index in range(1000):
                state = RequestLifecycle(request("state").metadata, clock)
                start = perf_counter()
                for target in (RequestState.VALIDATED, RequestState.CONTEXT_READY, RequestState.VERIFYING, RequestState.COMPLETED):
                    state.transition(target)
                transitions.append((perf_counter() - start) / 4)
                start = perf_counter(); LifecycleEvent(state.metadata, index, clock.now(), EventType.TOKEN, {"text": "x"}); events.append(perf_counter() - start)
            cancel.entered.clear(); blocking = runtime.submit(request("queue-active", "cancel")); assert cancel.entered.wait(3)
            queued = runtime.submit(request("queued"))
            try: runtime.submit(request("overflow")); raise AssertionError("Expected overload")
            except ContractError as exc: assert exc.code == "queue_overload"
            queue_metrics = runtime.metrics(); blocking.cancel(); blocking.result(3); queued.result(3)
        finally:
            shutdown = runtime.shutdown(3)
            assert shutdown.settled, shutdown
        return {"metadata": {"platform": platform.platform(), "python": platform.python_version(),
                              "processor": platform.processor(), "logical_cpus": psutil.cpu_count(),
                              "ram_bytes": psutil.virtual_memory().total, "available_ram_bytes": psutil.virtual_memory().available,
                              "delegate": "constant model-free Core contract fixture, not a neural model or production Core benchmark",
                              "dispatch_includes": "worker scheduling, bounded events, state checks and two real SQLite claim transactions",
                              "limits": asdict(limits)},
                "direct_fixture_stream": summarize(direct), "managed_dispatch": summarize(dispatch),
                "state_transition": summarize(transitions), "event_construction": summarize(events),
                "cooperative_cancel_to_settled_result": summarize(cancellation),
                "idle_resources": {"rss_before": before.rss, "rss_after": idle.rss,
                                   "rss_delta_bytes": idle.rss - before.rss,
                                   "private_before": getattr(before, "private", None), "private_after": getattr(idle, "private", None),
                                   "metrics": idle_metrics}, "queue_at_overload": queue_metrics,
                "shutdown": asdict(shutdown)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=30, choices=range(1, 65))
    args = parser.parse_args()
    args.output.write_text(json.dumps(run(args.samples), indent=2) + "\n", encoding="utf-8")
