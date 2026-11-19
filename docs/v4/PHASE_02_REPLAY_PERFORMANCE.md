# Phase02 replay protocol performance

Intel Core5 210H,12logical CPUs,16,788,951,040bytes RAM; Windows11 build26300, CPython3.14.4, same locked minimal CPU environment. Real perf_counter timings, constant model-free delegate and real SQLite. No physical i3 or neural inference claim. Original and completion evidence preserved.

| Comparable legacy fixture | Previous p50/p95 ms | Current p50/p95 ms | n |
|---|---:|---:|---:|
| direct_fixture_stream | 0.016350/0.031600 | 0.020600/0.027000 | 30 |
| managed_dispatch | 12.542900/16.664000 | 10.666750/13.807800 | 30 |
| state_transition | 0.000825/0.000925 | 0.000950/0.001575 | 1000 |
| event_construction | 0.002600/0.003100 | 0.002900/0.004700 | 1000 |
| cooperative_cancel_to_settled_result | 5.382550/6.926200 | 5.500150/6.756500 | 10 |

Different host/disk load and small samples preclude causal improvement claims. Previous legacy fixture dispatch12.5429ms/current10.66675ms; cancellation5.38255/current5.50015ms. No speedup guarantee; policy/fingerprint reads add work.

| New finite-window path | p50 ms | p95 ms | n |
|---|---:|---:|---:|
| mint | 2.77275 | 6.20300 | 30 |
| managed_dispatch_finite_identity | 18.54625 | 24.23340 | 30 |
| expired_terminal_cleanup | 4.39420 | 7.04610 | 7 |

Mint is separate from dispatch. Successful finite coordinator validation/prune and claim each use2transactions (independent clock floor, then validated transaction), plus1finish and1mint. An expiry observed after a pause may also commit its later floor separately while rejecting the claim. Zero retries. Disk latency buys replay protection on rejected admissions; future optimization must preserve that proof.

Retention probe:30requests, capacity4, window10s, trusted injected wall clock advanced11s every4requests. Maximum durable claim rows4, final retained handles2. Seven cleanup samples removed only expired definite terminal rows. Real perf_counter timings; no actual10second wait or crash/power-loss guarantee inferred. Active/uncertain preservation is tested separately. Both benchmark shutdowns reported no live lanes/unsettled requests.

Legacy idle RSS delta204800bytes (200KiB) versus prior192512bytes (188KiB); private delta233472bytes (228KiB), four threads unchanged. Warm finite-window runtime RSS delta98304bytes (96KiB) is a separate allocator-order snapshot, not additive or a worst-case per-request bound.

Reproduce: python -m tests.phase02_replay_benchmark --output <new-json-path>, PYTHONPATH=checkout and PYTHONDONTWRITEBYTECODE=1 in the existing locked env. Baseline run() fixture unchanged; finite mode has no old comparable equivalent. Cold import/thread startup/stream batch/IPC-N/A probes remain historical from the previous completion, not newly repeated.
