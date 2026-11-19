# Final Phase02 performance V2

Intel Core5 210H,12logical CPUs,16,788,951,040bytes RAM, Windows11 build26300, CPython3.14.4. Real perf_counter/psutil measurements; model-free fixtures, no actual inference/cloud/physical i3. Test budget plugins are not loaded by the benchmark. Raw summary: PHASE_02_EXECUTION_BENCHMARK.json.

| Equivalent coordinator fixture | Previous p50/p95 ms | Current p50/p95 ms | n |
|---|---:|---:|---:|
| managed_dispatch | 13.75380/16.81810 | 14.52360/18.11790 | 30 |
| cooperative_cancel_to_settled_result | 6.84935/8.12950 | 6.06850/7.73950 | 10 |
| managed_dispatch_finite_identity | 22.80525/28.05400 | 24.17930/32.93770 | 30 |
| mint | 3.59395/5.65470 | 4.22550/7.51340 | 30 |

No causal speedup claimed. Different host pressure/imports/allocator/disk state and small samples dominate variability. Baseline fixture code is unchanged and does not exercise real Agent or provider latency. Finite mint is separate from dispatch; cleanup uses an injected validity clock but real timing.

| New actual-entry fixture | p50 ms | p95 ms | n |
|---|---:|---:|---:|
| direct_real_agent_scoped_fixture | 0.05135 | 0.14130 | 30 |
| managed_real_agent | 15.13095 | 20.35730 | 30 |
| real_agent_cooperative_cancel | 8.52490 | 10.07600 | 10 |
| boundary_cold_store_startup | 24.17810 | 28.25750 | 5 |
| owned_shutdown | 0.23635 | 0.46230 | 6 |

Direct actual Agent runs inside a supplied scope; managed actual Agent includes coordinator/SQLite/caller handoff. Both use constant patched provider output, no models or native mutation. Safety overhead is not neural generation latency. First boundary startup over an existing store: 8.23310ms. Idle boundary RSS delta98304bytes (96KiB), process peak working set42586112bytes, final RSS42381312bytes, measured process CPU0.59375seconds for the combined actual-entry probe. These are process/allocator snapshots, not a worst-case per-request RAM bound.

Four coordinator threads remain fixed. Default legacy core reservation allows one executing turn plus16pending, with18pre-admission/handoff slots and32weak session owners; old orchestration pools are bounded1..4children and parent-owned. Model calls and tools are separately serialized per request; no replacement pool is created on timeout. Caller stdin can remain pending after logical cancellation and is reported, not declared killed.

No new process worker/IPC/Job Object: startup/cancel/cleanup figures above measure existing request lanes and cooperative fixtures, not process-tree termination. Existing lease crash/reap and native transport tests remain separate evidence. Unsafe IO/remote execution has no proven hard abort; retained work is bounded and visible. No worker-termination latency is fabricated.

Reproduce: python -m tests.phase02_execution_benchmark --output <new-json-path>, PYTHONPATH=checkout, PYTHONDONTWRITEBYTECODE=1 in locked environment. The benchmark patches only provider replies and its own temporary ledger. It never opens/migrates production DB. Actual production V4 tables remained absent in read-only inventory. Physical i3/8GB acceptance remains open.
