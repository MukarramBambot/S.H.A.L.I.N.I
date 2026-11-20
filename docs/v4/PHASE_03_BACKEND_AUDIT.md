# Phase03 pre-implementation backend audit

2026-11-21. Verified10daefaade7440f811291396f95fe40f9497a71e on codex/v4-phase00-audit; no tracked user edits, seven existing user-owned untracked files preserved. Explicit current Phase03 directive authorizes this work; earlier review gates are historical, not a request for repeated approval. Phase04 not authorized. Read00/00.5/00.6/01 acceptance, latest02V4 acceptance/operation/isolation/security/replay/fault reports, roadmap/state/master map and defect register. docs/AGENTS.md is historical architecture context; no nested runtime instructions.

## Phase02.5 reconciliation

No standalone V4 Phase02.5 roadmap entry/specification/acceptance report exists in this checkout. Search .planning and docs/v4 finds a TASK named02.5 in V4-PHASE-02-COMPLETION-PLAN.md. Its own requirements: bound interrupt hooks, linearize settlement,50ms SQLite contention bound, validate event ordering and clean failed startup. Actual lifecycle_runtime.py fixed interrupt lane/terminal settlement/sequence checks; request_claims.py transactions; test_v4_lifecycle_hardening.py cancellation hook, terminal race, storage/order and startup tests implement and verify those requirements. They run again in the full baseline, independently of read-worker isolation. Historical completion overall PARTIAL remains preserved; newer02acceptance closes the scoped containment gate. No separate undefined02.5phase is invented or marked PASS. Current explicit03authorization and latest02PASS permit proceeding.

## Reproduced baseline

Existing Phase00.6 locked minimal Windows CPU test-venv, CPython3.14.4, explicit tests.execution_plugin and no budget plugin:346passed/0failed/1privilege-skip/6training-deselected,45subtests in38.46s. Exact command/IDs/log retained in Phase03 evidence. No retraining-based ShaliniT1Tests/StageA setup executed. Clean minimal venv intentionally lacks TensorFlow. Existing host Python already supplies TensorFlow/NumPy and will be used separately for genuine trained-weight integration without installation/download.

## Existing implementations and truthful T1 capability

| Source | Finding / reuse |
|---|---|
| brain/contracts/api.py, adapters.ExistingModelAdapter | Existing typed model protocol, explicit family selection and loaded-backend wrapper; lacks versioned capability/registry/artifact lifecycle. Preserve ABI; extend through existing coordinator model route |
| brain/contracts/lifecycle.py/lifecycle_runtime.py | Existing fixed scheduler, model route, backpressure, context/tool boundary, durable claims/events/cancel/interrupt lanes; no replacement scheduler |
| brain/contracts/request_claims.py/identity_rollout.py/failure_policy.py | Existing signed/scoped replay protocol, tombstones, intent/unknown reconciliation, rollout and narrow fallback; preserve implementation/prod-disabled policy |
| brain/inference/shalini_t1_backend.py:T1Backend | Actual CPU autoregressive decoder, messages joined by literal newline, BOS added, UTF-8 byte tokenizer, max output/config/context checked, true incremental UTF-8 text fragments, Event/deadline checks between model calls; individual TensorFlow kernels/import/load/unload can remain noninterruptible |
| brain/transformer/tokenizer.py:T1Tokenizer | Exact version1utf8-byte, vocabulary258, BOS256/EOS257, lossless valid UTF-8 roundtrip; emitted text incrementally decodes bytes/replaces controls. Package __init__ imports TF, so importing tokenizer is not a minimal-core-safe discovery action |
| brain/transformer/experiment.py:load_checkpoint | Local manifest1known-pinned legacyH5 or manifest2storedNPZ arrays; manifest/weights size/hash/layout/dtype/finite checks, no pickle or model architecture deserialization; reuse, do not retrain |
| brain/data/checkpoints/t1-phase06-disjoint | Existing manifest2t1-decoder-v1,25,824parameters,48synthetic training steps, context1024,hidden32/intermediate64/layers1/heads2/kv1. Manifest SHA256 fa8fcee80d4b7962d4c25b27208e0bd647f09a4a963ec1b29328d034d8eb8b24; model.npz a9802b5dcc1e859044e23a01990338224f024e6e7bea2d2b06a1469d40eb4abf |
| T1 training metadata | Four synthetic train/validation ASCII cycles; recorded train loss0.24766/validation3.64364. These are OLD artifact metadata, not newly measured training or general coding/reasoning capability |
| brain/data/checkpoints/t1-v3-reference | Existing legacy checkpoint; preserved. New secure adapter supports pinned version1/2within bounded PoC dimensions; no format conversion |
| tools/windows_write.py:WindowsWriter._pin/_metadata | Reuse ancestor handles, NTFS final-name/reparse/hardlink checks for byte snapshots. Do not grant write authority or execute a transaction. Stage identical validated bytes in private temporary directory before original loader to close source TOCTOU |
| brain/resources/budget.py/profiles.py | Existing CPU LOW-END profile1800MiB/2threads/context1024/output128 plus ModelLease and estimated TF cold450MiB/warm64MiB with256MiB system reserve. Reuse; current actual measurements still required, not a physical8GB/i3 claim |
| brain/inference/llama_backend.py/CoreHost | Preserve Qwen and existing T1/auto compatibility interfaces/defaults. New registry only registers T1; no silent fallback or external model enablement |
| brain/worker_supervisor.py | Existing disposable closed file-read worker is unsuitable for stateful T1/token kernels or32MiB binary artifacts. No new worker framework; owned model slot plus original interrupt lane contain unsupported stalls |

T1 supports prompt-based text generation and real native incremental decoded-text streaming, not tool execution, multimodal/classification/coding guarantees. Streaming API does not expose final token counts; usage stays unavailable, never inferred from chunk/character counts. Buffered generate exposes native counts internally but no fabricated cross-mode usage. No per-token process spawn. Health registration is distinct from validated artifact, model load and verified inference.

Initial03CPU limits reuse measured PoC/checkpoint/LOW-END boundaries: one model/one request, original scheduler with configurable pending1..16/buffer4..64, context<=1024/output<=128, CPU threads1..profile ceiling, source artifact32MiB cap. Exact UTF-8 byte+BOS+output reservation rejects rather than truncates. Larger architectures need separately reviewed resource/capability limits. Optional clean T1 dependency profile, privileged symlink and physicalG6/release gates remain open even if existing-host real inference succeeds.


### Numbered02.5task acceptance traced independently

| Original task requirement | Actual regression evidence |
|---|---|
| Bound interrupt hook lane | test_blocked_cancel_hook_does_not_block_watchdog_or_shutdown; test_repeated_concurrent_cancellation_invokes_hook_at_most_once |
| Linearize final settlement | test_cancellation_at_final_settlement_preserves_effect_metadata; test_late_cancel_after_success_is_noop |
| Bound SQLite contention/rollback | test_sqlite_lock_fails_admission_without_orphan_claim; test_interrupted_sqlite_transaction_rolls_back_claim |
| Validate stream order | test_bad_stream_sequence_fails_without_replay |
| Clean failed startup | test_worker_startup_failure_joins_prior_workers; test_shutdown_closes_admission_and_reaps_all_owned_lanes |

These named cases from tests/test_v4_lifecycle_hardening.py passed in the independently reproduced346baseline and final401suite. This verifies those specific criteria; it does not relabel an undefined standalone Phase02.5or erase historical PARTIAL reports.
