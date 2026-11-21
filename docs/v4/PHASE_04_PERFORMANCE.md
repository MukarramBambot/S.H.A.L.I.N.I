# Phase04 measured performance

Actual host: Intel Core 5 210H, 12 logical CPUs, 16788951040 physical bytes RAM, Windows-11-10.0.26300-SP0, CPython3.14.4 Windows AMD64. This is the development host; physical i3-1215U/8GB G6 remains untested/blocked. Background host pressure was significant: real T1 probe initially measured 1171771392 available bytes. No RAM reserve was lowered.

## Storage/context benchmark

Reproduce in locked Phase00.6 minimal CPU environment: `python -m tests.phase04_memory_benchmark --output <qa-json>`, PYTHONPATH=checkout. Script uses disposable existing-BrainSQLiteStore schema, additive memory migration and trusted nonprivate fixture seed of1000rows (45390 UTF8 content bytes, 43–46 per row). Fake Echo model and synthetic governor are explicit: these measurements isolate memory/storage/context, not neural latency or real hardware model admission.20samples per operation,100total coordinator requests. Keyword mode disables FTS only in the disposable QA DB and restores it. Final results in PHASE_04_BENCHMARK.json.

| Operation | n | p50 ms | p95 ms |
|---|---:|---:|---:|
| insert | 20 | 193.999 | 463.404 |
| update | 20 | 204.597 | 280.240 |
| keyword | 20 | 143.590 | 221.025 |
| fts | 20 | 125.961 | 265.584 |
| context_build | 20 | 126.485 | 173.956 |
| model_free_pipeline | 20 | 357.956 | 535.228 |

Startup 0.097405s; DB before seed 155648bytes, after seed 1015808, final including live DB/WAL/SHM footprint 1073152. Restart integrity 0.061825s. Process RSS 46907392 -> 52981760bytes, peak 53964800. This process includes imported Core/test doubles; it is not incremental per-record allocator usage. No model loaded.

Concurrent trusted storage reads:4threads/40attempts, 20completed, 20bounded memory_storage_busy refusals, 0.882286s total. Connection gate intentionally serializes to one handle, not40parallel SQLite connections or invisible retries. The normal runtime admits one active Core request; direct concurrent read calls are benchmark-only with explicit request admissions. Do not advertise all40as successful throughput. Memory/disk limits are policy/admission bounds, not hard OS quotas; legacy writers/WAL/backups are separate disk obligations. No target i3 or max-capacity50k benchmark claim.

## Genuine existing-weight T1 probe

Reproduce using the already installed optional TensorFlow host environment: `python -m tests.phase04_memory_probe --checkpoint brain/data/checkpoints/t1-phase06-disjoint --output <qa-json>`. It creates only disposable QA storage/model lease, never changes production/defaults or downloads/trains weights. Actual backend: TensorFlow2.22.0rc0, NumPy2.4.4; existing25824parameter synthetic T1. Source checkpoint/tokenizer/manifest SHA256s before and after are identical in PHASE_04_REAL_T1_RESULTS.json.

Cold context+generation 74.712112s; warm context+generation 10.316663s; restart buffered context 18.445223s. These are single observations, not p50/p95 populations. First prompt 252native byte+BOS tokens +16reserved; restart prompt 947+16<=1024. Actual first output 'a'; same constructed-context original native output matched. Restart buffered output matched original too;2history sources and fact survived reopening. Retrieval is verified; neural semantic understanding is not.

Cancellation synchronized after a REAL trained token computation and before publication, 0.037739s observed, followed by no captured cancelled turn. It does not measure arbitrary kernel hard-abort latency. First shutdown 0.014025s; lease/manager stopped. RSS 36945920 -> 443068416bytes, peak 443281408. TensorFlow process pools remain resident after model references/lease release; no claim RSS returns to zero. Native startup/kernel time dominates this small memory implementation. No measurements justify new embeddings, quantization, KV-cache or specialized network work in this phase.

## Resource-pressure evidence

Ordinary regression previously reproduced401baseline passes. Two subsequent full runs encountered actual RAM-admission failures, and the later run also had worker cleanup/deadline timing failures. They are retained in PHASE_04_TEST_RESULTS.json. Synthetic test headroom, if used for deterministic contract regression, is explicitly separated and cannot certify hardware admission/performance. All user applications and working environments are preserved; no unrelated process was terminated to manufacture headroom.
