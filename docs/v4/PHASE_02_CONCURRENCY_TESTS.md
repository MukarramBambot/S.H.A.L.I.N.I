# Phase02 concurrency tests and measurements

Final clean locked Windows CPU environment: CPython3.14.4, pytest plugin autoload disabled, existing Phase00.6 minimal environment; no installation changes. Exact invocation and testcase IDs are in PHASE_02_TEST_RESULTS.json. Final selected regression: **211 passed,1 skipped,6 deselected,45 subtests passed,11.44seconds**. The skipped native symlink fixture requires Windows privilege1314. Six training cases were excluded by scope and five StageA neural cases were not collected. This is the existing nontraining regression profile, not a claim that all optional/model/training tests ran. Twenty-two lifecycle cases are included. Six rebrand integrity checks and pip check passed.

Coverage includes legal/illegal/terminal races, validated events, queued cancellation, streamed cancellation/overflow/disconnect, pending consent, native staged rollback, separate-project context isolation, same-session FIFO with other-session progress, model/tool independent capacity, duplicate IDs across coordinator restarts, FakeClock deadlines, queue/retention overload, backend timeout/failure, memory DB failure, strict authorization, actual unified and legacy adapters, partial multiwrite evidence, terminal journal failure and shutdown with an uninterruptible delegate. Cooperative fixture teardown checks no remaining owned threads; the deliberately stuck delegate first reports unsettled, then is released and joined.

## Actual host benchmark

Intel Core5 210H,12 logical CPUs,16,788,951,040 bytes RAM, Windows11 build26300, CPython3.14.4. This is not the target i3/8GB machine. PHASE_02_BENCHMARK.json retains raw summary and environment; `python -m tests.phase02_benchmark --output <path>` reproduces it with disposable SQLite storage.

| Metric | Measured median |
|---|---:|
| Direct constant Core-contract fixture,30 calls | 21.15 microseconds |
| Managed dispatch,30 calls | 12.3141 ms |
| State transition,1000 samples normalized over4 transitions | 1.025 microseconds |
| Validated event construction,1000 samples | 3.000 microseconds |
| Cooperative cancel to settled result,10 calls | 5.49855 ms |

Managed dispatch includes worker scheduling/events/checks and two actual SQLite transactions. It measures orchestration over a constant fixture, not full production Core/model inference. Dispatch p95 was18.6279ms; cancel p956.7832ms, exploratory small samples, no latency guarantee. Idle RSS delta163,840bytes (160KiB), private delta180,224bytes (176KiB), with3 owned threads. Queue overload recorded1active/1pending and rejected further admission. Final shutdown returned no live threads/unsettled requests. These process snapshots include allocator/host noise; they are not neural memory measurements or a universal per-request RAM estimate.


Baseline: `c5389046159d24b7fa85ccdbbd3dab58116420d5`, branch `codex/v4-phase00-audit`, 2026-11-19. Phase01 covered fingerprint matched `v2:sha256:aa9870b9dad51047c218a2636347e1777558ba929bc124d0d8adcfe951b9fc6b` before updating tracking. Phase00.5 authorization acceptance remains applicable; Phase00.6 is PASS only for its minimal Windows CPU profile. No new dependency, model download, training, native inference, production routing change or Phase03 work.


## Completion addendum (2026-11-19)

Historical evidence above preserved. Current implementation/acceptance is documented in [final acceptance](PHASE_02_FINAL_ACCEPTANCE.md):223pass/1skip/6deselected,45subtests;0failed. Bounded interrupt lane, atomic terminal settlement,50ms claim lock waits, validated incoming stream order and startup cleanup added. Four default owned threads. Overall PARTIAL; no universal hard interruption, Phase03 not started. Original JSON remains unchanged; completion evidence stored separately.
