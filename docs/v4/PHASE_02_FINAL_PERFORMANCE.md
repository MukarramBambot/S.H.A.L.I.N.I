# Final Phase02 performance

Intel Core5 210H,12logical CPUs,16,788,951,040bytes RAM, Windows11 build26300, CPython3.14.4. Constant model-free fixture with real SQLite; no physical i3 or neural inference claim. Current process imports closure/TOML helpers in addition to prior harness modules, so absolute RSS is not an equal-import comparison. No causal speedup or hard latency guarantee.

| Existing fixture | Prior p50/p95 ms | Current p50/p95 ms | n |
|---|---:|---:|---:|
| managed_dispatch | 10.66675/13.80780 | 13.75380/16.81810 | 30 |
| cooperative_cancel_to_settled_result | 5.50015/6.75650 | 6.84935/8.12950 | 10 |
| mint | 2.77275/6.20300 | 3.59395/5.65470 | 30 |
| managed_dispatch_finite_identity | 18.54625/24.23340 | 22.80525/28.05400 | 30 |

The current sample is slower; added durability/queries and host/disk variation are not separated causally. Finite identity mint is separate from dispatch. Fixture Core route performs no real file write, so native-intent overhead is measured separately below.

| Closure probe | p50 ms | p95 ms | n |
|---|---:|---:|---:|
| coordinator_thread_startup | 0.91380 | 1.46530 | 10 |
| settled_idle_shutdown | 0.26405 | 0.53110 | 10 |
| legacy_claim | 5.46015 | 7.26150 | 10 |
| execution_intent | 5.19155 | 6.83160 | 10 |
| commit_record | 5.25840 | 6.68990 | 10 |
| migration_100_legacy_records | 6.85030 | 8.05050 | 5 |
| reconcile_100_records | 7.58960 | 8.71410 | 5 |
| validated_backup_100_records | 14.31920 | 18.13900 | 5 |

Metadata-only intent/commit probes do not perform a native file effect. Migration/reconciliation uses100definite legacy rows in each of5disposable stores; validated backup includes quick_check and state/file hashes. File growth was98304->167936bytes in each sample (+69632bytes), with100archived identities retained. This is working-set compaction, not a disk reduction. No VACUUM, record loss or production maintenance.

Closure probe process CPU time0.375seconds total (not utilization percentage, per-request CPU budget or neural overhead). Default coordinator has4owned threads; idle RSS delta212992bytes (208KiB), private233472bytes (228KiB); warm finite runtime delta102400bytes (100KiB) is allocator-order noise, not additive memory reservation. New row bounds are live128(default), archive10000(default), <=8execution entries/request; uncertain rows pin capacity.

Worker startup is owned thread startup, not process spawn. Worker termination latency N/A: no new disposable process and no unsafe thread kill. All cooperative benchmark shutdowns settled; blocked fixtures report incomplete until explicitly released. Existing process-owner crash test is safety evidence, not a benchmark. Backup progress deadline cannot interrupt unresponsive OS I/O.

Reproduce: python -m tests.phase02_closure_benchmark --output <new-json-path> with PYTHONPATH=checkout/PYTHONDONTWRITEBYTECODE=1 in the existing locked env. Raw summaries/environment/database growth in PHASE_02_CLOSURE_BENCHMARK.json. Finite retention clock is injected/advanced for cleanup; perf_counter latency is real. Cold inference/physical device/UI tests not run.


## Supervised-read milestone measurements — 2026-11-20

Current benchmark: PHASE_02_ISOLATION_BENCHMARK.json; exact implementation tests in FINAL_ACCEPTANCE_V4. Prior figures above remain historical. Core 5 210H,12logical CPUs,16,788,951,040bytes RAM, Windows11 build26300, CPython3.14.4, existing locked minimal CPU venv. No budget plugin, real model/cloud/physical i3 run. perf_counter/psutil; model-free constant providers, temporary ledgers and actual Windows read processes. Spawn reimports the benchmark entry module, so startup includes that import/Windows/antivirus overhead; it is not an estimate of every GUI process startup.

| Fixture | p50 ms | p95 ms | n |
|---|---:|---:|---:|
| Original equivalent coordinator dispatch | 13.07565 | 16.47010 | 30 |
| Original cooperative cancel | 6.63625 | 8.98240 | 10 |
| Finite identity dispatch | 19.34870 | 25.06860 | 30 |
| Finite identity issuance | 3.12675 | 4.98080 | 30 |
| managed_real_agent | 17.37645 | 23.72960 | 30 |
| real_agent_cooperative_cancel | 10.49105 | 13.21120 | 10 |
| boundary_cold_store_startup | 28.66040 | 40.63860 | 5 |
| owned_shutdown | 0.20880 | 0.69770 | 6 |
| dispatch | 758.14150 | 947.88510 | 10 |
| startup_to_ready | 702.76105 | 897.99930 | 10 |
| cleanup | 49.72810 | 60.38820 | 10 |
| cancellation_to_reaped | 88.58575 | 92.00450 | 10 |
| idle_shutdown | 0.00700 | 0.01810 | 10 |

Worker ready RSS peak 39735296bytes; parent idle RSS before/after 43966464/44855296bytes; parent peak working set 44892160bytes; parent CPU 0.390625seconds across worker probe. Ready RSS samples cover the worker, not a sampled aggregate child-tree peak; parent CPU excludes child CPU. Job memory ceilings384MiB each/two jobs768MiB are configured limits, not measured total RAM. Raw per-worker samples retained. No remaining child processes at benchmark exit: [].

Actual queue saturation test holds2real jobs and rejects12further admissions; supervisor queue0, each job process cap4, IPC16KiB, per-process256MiB/job384MiB. Existing coordinator overload fixture and finite row-capacity/cleanup metrics remain in raw JSON. Existing legacy active1/pending16/handoffs18/fixed4lanes unchanged. Shutdown duration shown for settled lanes/jobs; blocked unsafe owners/failed cleanup are reported incomplete rather than assigned a fabricated kill time. Read cleanup includes50ms graceful wait before safe job termination; maximum configured wait phases approximately1.55s plus OS-call overhead, not a hard kernel timeout.

Spawned reads cost hundreds of milliseconds here; ordinary inline reads can be much faster. This is a measured isolation cost, not optimization. Equivalent coordinator fixtures alone can be compared with earlier13.75ms/22.81ms/3.59ms/6.85ms; they do not include real read isolation or neural latency. No causal speedup, healthy deployment admission or physical i3/8GB claim. Reproduce in locked environment: python -m tests.phase02_isolation_benchmark --output <new-json-path>, PYTHONPATH=checkout, PYTHONDONTWRITEBYTECODE=1. No production DB opened by benchmark; read-only production inventory separate.
