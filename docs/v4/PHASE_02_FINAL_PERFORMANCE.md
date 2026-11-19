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
