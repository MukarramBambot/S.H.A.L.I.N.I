# Phase03 actual-host performance

Core 5 210H confirmed via Win32_Processor:8cores/12logical CPUs; RAM16,788,951,040bytes; Windows11 build26300/CPython3.14.4AMD64. Existing host TensorFlow2.22.0rc0/NumPy2.4.4, CPU2intra/1inter threads. No new packages/training/weights or physical i3 claim. Raw final positive, earlier positive summaries and actual low-RAM refusal/recovery: PHASE_03_REAL_T1_RESULTS.json.

| Equivalent final-code fixture | p50 ms | p95 ms | n |
|---|---:|---:|---:|
| Trusted T1 registration (already imported modules) | 0.00600 | 0.02560 | 30 |
| Explicit registry selection | 0.00115 | 0.00500 | 30 |
| Warm generation,abc/16-token reservation | 1332.09360 | 2786.10020 | 10 |
| Native first decoded-text chunk | 136.25530 | 231.29150 | 10 |
| Cancel after real first text through settled model owner and unload | 77.69640 | 94.53390 | 5 |

Fresh-process first request 21.23555s (n1); native model initialization including TensorFlow import 19.95439s (n1); final request-runtime shutdown/model unload 5.28010ms (n1). p95 not invented for singleton cold/load/shutdown observations. Buffered result and recovered generation match original backend. Model generation stops at EOS; original baseline count4prompt/14completion tokens for this synthetic sample. First decoded-text chunk is not first sampled token; native stream usage unavailable.

Process idle RSS 33341440bytes; after unload 416509952bytes; peak working set 446500864bytes. TensorFlow runtime/allocator remains resident, so unload is not full RSS release. These process snapshots include Python/TF/model and do not measure every architecture/context or system-wide peak.

Configured/tested concurrency1model/1generation; queue saturation rejects excess work and shared governor cannot load a second model. No measured case justifies higher concurrency. Queue/event/context/output and existing resource admission remain active during benchmarking. Probe uses isolated QA ledger/lease; no production DB/model/default lease migration.

One repeat was rejected while available RAM observed662.17MiBafterward, below cold estimate450+reserve256=706MiB. Natural recovery to1126.8MiBallowed the final full probe. No limit lowered. The rejected attempt is not folded into successful latency percentiles; it is separate resource-admission evidence. Earlier positive cold31s/warm1.44s and initial cold42s/warm1.04s varied with host/import/cache load; no causal speedup claimed. Benchmarks are small samples and can run alongside other desktop activity.

Phase02 read-worker startup702.76ms/read758.14ms/cancel88.59ms/cleanup49.73ms are DIFFERENT fixtures. They do not predict model import/inference latency and were not weakened for this work. T1 uses no per-token process or new worker framework.

Reproduce: existing optional host Python, PYTHONPATH=checkout/PYTHONDONTWRITEBYTECODE=1, python -m tests.phase03_backend_probe --checkpoint <existing-approved-checkpoint> --output <new-json-path>. Cold means fresh Python/TF process with potentially warm OS file cache, not a rebooted machine. Tests use the locked minimal CPU environment separately and do not substitute fake adapters for this real neural evidence. Physical i3-1215U/8GB/maximum-context/representative coding performance remains unmeasured.
