# Phase02 performance comparison

Same constant model-free fixture, same clean interpreter/host and real SQLite transactions; original benchmark retained. Different host load and small samples prohibit causal speedup claims. No neural inference or physical i3 measurement. RAM16,788,951,040bytes; Core5 210H/12logical CPU; Windows11 build26300; Python3.14.4.

| Metric | Old p50 / p95 | Completion p50 / p95 | n |
|---|---:|---:|---:|
| direct_fixture_stream (ms) | 0.021150 / 0.042500 | 0.016350 / 0.031600 | 30 |
| managed_dispatch (ms) | 12.314100 / 18.627900 | 12.542900 / 16.664000 | 30 |
| state_transition (ms) | 0.001025 / 0.001250 | 0.000825 / 0.000925 | 1000 |
| event_construction (ms) | 0.003000 / 0.003800 | 0.002600 / 0.003100 | 1000 |
| cooperative_cancel_to_settled_result (ms) | 5.498550 / 6.783200 | 5.382550 / 6.926200 | 10 |

| New probe | p50 ms | p95 ms | n |
|---|---:|---:|---:|
| cold_module_import_fresh_interpreter | 155.9849 | 158.6889 | 5 |
| thread_coordinator_startup | 1.8860 | 4.5576 | 10 |
| settled_idle_shutdown | 0.2353 | 0.2969 | 10 |
| stream_20_tokens_end_to_end | 10.1224 | 12.5463 | 10 |
| batch_queue_seconds_per_request | 14.8317 | 47.1015 | 5 |

Cold measurement is module import inside5 fresh interpreters, excluding interpreter launch wall time. Coordinator startup measures10 thread-lane constructions with preinitialized claims; it is not a process-worker startup. IPC N/A: no new runtime process transport. Fixed benchmark subprocess code only imports the module, has timeout10s and is reaped by subprocess.run.

Streaming measurement is20fixture chunks including dispatch/journal, not isolated neural/token latency. Queue samples are5batches of10requests, median14.83168ms/request (~67.42requests/s), p9547.10147ms/request; includes SQLite and scheduling. No production throughput guarantee.

Idle RSS old+163840bytes/new+192512bytes (160/188KiB); private old+180224bytes/new+233472bytes (176/228KiB). Threads3->4 for the bounded interrupt lane. One active blocked fixture RSS delta57344bytes, tracemalloc delta8077bytes. This is an allocator snapshot, not a worst-case per-request bound. All cooperative benchmark shutdowns returned no live threads/unsettled requests.

Reproduce: python -m tests.phase02_completion_benchmark --output <new-json-path> in the clean locked env, PYTHONPATH=checkout/PYTHONDONTWRITEBYTECODE=1. Existing limits and two real claim transactions match the old fixture. The extended probes have no old counterpart and are not compared as improvements.

Completion checkpoint: 2026-11-19, base `a90442a46d5c249da9c8123910e46a519e5b146b`, branch `codex/v4-phase00-audit`. Original Phase02 reports/JSON remain historical evidence; this completion series supersedes their current implementation descriptions. No Phase03 work.
