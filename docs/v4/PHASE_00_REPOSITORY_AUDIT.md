# V4.0 Phase 00 repository audit

2026-11-19. **PASS for audit completion; unresolved release risks remain.** No runtime implementation changes. Phase 01 has not started.

## Recovery and repository

Verified checkout: `D:\Projects\Shalini\S.H.A.L.I.N.I`. Starting branch master, HEAD `bba22456763a8e28a1e6a2562f711a500c1edae4`. Created `codex/v4-phase00-audit` at that HEAD. Local branches: master and this audit branch. Recent history: bba2245 Stage A research; c274835 master audit; 03bd66e Phase 07 performance; 6000855 Phase 06; 825c37c Phase 05. No reset, stash, clean or history rewrite.

Seven pre-existing untracked files remain user-owned and excluded from staging: `.planning/AUDIT-BRAIN-V3-2026-11-16.md`, `.planning/state.json`, `docs/SHALINI_BRAIN_V2_IMPLEMENTATION.md`, `docs/SHALINI_BRAIN_V3_GAP_ANALYSIS.md`, `docs/SHALINI_FULL_SYSTEM_AUDIT.md`, `docs/SHALINI_MODEL_INDEPENDENCE_READINESS.md`, `docs/SHALINI_VERIFICATION_COMMANDS.md`.

Read tracked GSD state/roadmap, prior phase acceptance/verification, master audit, Stage A reports and descriptive `docs/AGENTS.md`. Installed GSD CLI is `C:/Users/Mukarram/.claude/gsd-core/bin/gsd-tools.cjs`; existing plan-structure and covered-file fingerprint conventions are reused. Prior human/hardware evidence remains historical rather than newly executed.

| Area | Ownership |
|---|---|
| Entry points | main.py; shalini_dashboard.py; shalini_hud.py; shalini_overlay.py |
| Application/Core | brain/application.py; brain/request.py; brain/core.py |
| Cognition | brain/cognition/: task state, deterministic routing, typed workflow, reasoning/planning |
| Persistence | brain/knowledge/: SQLite, typed records, FTS, migration, TOON context |
| Coding | brain/coding/: verified code snapshots, repository mapping, reviewed patches |
| Inference/resources | brain/inference/; brain/resources/: adapters, child supervision, budgets and leases |
| Neural/research | brain/transformer/; brain/research/: T1 architecture and isolated experiments |
| Tools/control | tools/: strict and legacy dispatch; brain/computer/: approved Windows control |
| Compatibility | agents/, memory/, legacy router/providers/Ollama, JARVIS aliases |
| Verification | tests/ integration/acceptance/benchmark runners; root test scripts also include live/manual side effects |

`requirements.txt` mixes browser, GUI and voice requirements. Its comment says voice packages are commented, but they are active. TensorFlow and NumPy required by neural code are absent. Mostly lower bounds and no tested lock mean the existing environment does not prove clean installation. Playwright browsers/WebView2 are additional prerequisites. Measured Python is 3.14.4, TensorFlow 2.22.0rc0. No packages installed, assets downloaded or models trained. Local archives/reference assets and model/database files were not deleted or extracted.

## Four interface traces and default route

| Interface | Trace |
|---|---|
| Terminal | main.py:main -> application_session("text", history_channel="terminal") -> handle/run. Input loop handles EOF/Ctrl+C; finally closes application. Orchestrator flag can select plain legacy Agent. |
| Dashboard | shalini_dashboard.py API lazily creates application_session with dashboard channel; asynchronous front-end request/progress polling; shared cleanup on close. WebView2 and desktop pinning are surface-specific. |
| HUD | shalini_hud.py API -> application session with hud channel; WebView close event and finally close application. Front end receives rendered results and polls task progress. |
| Overlay | shalini_overlay.py background request -> overlay session -> Tk after render; pending flag avoids duplicate asks; Global Feed shows result; quit closes host/Tk. |

All four converge on Core **only when `config.BRAIN_CORE_ENABLED=True`**. Current `config.py:18–22`: strict writer false, project root None, Core false. `ORCHESTRATOR_ENABLED=True` at line117. Default launch therefore remains legacy Orchestrator/Agent. Core backend default is tools, with explicit configuration required for T1/Qwen. An opt-in acceptance harness does not alter default launch behavior. Default legacy routing can use configured remote providers; it is not inherently offline-only.

Unified text sessions require typed writes and trusted confirmation. This audit adds no GUI consent dialog. Historical human GUI, physical voice, playback interruption and terminal consent results are not Phase 00 reruns. The earlier failed spoken-write result is not a pass. Text-first Phase03 revised the original voice-inclusive scope; voice/LiveKit work remains deferred.

## Core, trust and task lifecycle

`CoreHost` in brain/application.py lazily builds one Core per process, serializes submissions through a slot, tracks active cancellation and performs idle/close cleanup. `UnifiedSession` constructs BrainRequest, session/history scope and confirmation context, then renders structured outcomes. Per-user model leases refuse simultaneous managed heavy models; this is not a shared cross-process inference daemon.

`brain/request.py` carries content/source, cancellation and time/output/tool budgets. `ShaliniBrainCore.submit` validates nonempty bounded input, source and elapsed deadline; `ask` owns orchestration. `task_state.py` enforces bounded transitions and journals observations. `task_router.py` handles deterministic operations before generation. `workflow.py` parses typed `/task` plans and validates before executing; default bounds include four steps, three file operations and bounded step time. submit distinguishes COMPLETED_VERIFIED from COMPLETED_UNVERIFIED. A generated response is not verified task correctness.

Read operations are project-scoped. `_write_proposal` enters strict scope, preview/hash and fresh trusted approval before native commit. Neural text is advisory and cannot mint authority. Journals retain bounded/redacted evidence rather than file payloads or reusable approval tokens. `recover_task` inspects project-scoped history, never automatically replays uncertain writes. Request cancellation propagates through task/controller/writer/backend; close cancels pending work. TensorFlow cancellation is cooperative between operations, not instantaneous import/kernel preemption.

Legacy agents/orchestrator.py plans at most eight dependency-ordered steps in parallel waves and aggregates model text through Agent/router/providers and legacy memory. Futures are awaited without a Core-wide cancellation/deadline envelope. Provider HTTP timeouts/retries do not establish an end-to-end task deadline. Its outcome strings are not the unified verification contract.

## Brain Core versus neural model

Brain Core owns policy, tools, memory, planning, verification, recovery and budgets. T1 owns numerical next-token prediction. `brain/transformer/{architecture,attention,feedforward,tokenizer,config,experiment}.py` provide the small CPU decoder with normalization, rotary causal attention, gated feed-forward, residuals and byte tokens. `brain/inference/shalini_t1_backend.py:T1Backend` adapts existing weights to inference/stream/cancel/time limits. T1 is a **25,824-parameter research model**; sequence continuation does not establish coding capability.

Checkpoint manifests/arrays have bounded layout/hash validation and legacy checkpoint provenance checks. Graph decoding recomputes prefixes without a KV cache. Unloading drops model references but TensorFlow pools/runtime can remain allocated. The older transformer/train.py demonstration/tokenizer path is distinct from active T1 inference. Stage A has three 71,088-parameter research controls and a T2 Micro specification (804,480 parameters), not a production T2 backend. Stage B remains unstarted. No training ran here.

`brain/inference/llama_backend.py:LlamaBackend` preserves Qwen GGUF compatibility: authenticated loopback HTTP, supervised child, CPU configuration, native token/context accounting, cancellation and restart. `windows_job.py` contains Windows child cleanup; model_manager.py selects/loads backends. Startup fallback does not authorize silent generation substitution. cpu_runtime.py retains compatibility and explicitly simulated fallback modes; these cannot substantiate trained-weight inference. Both existing-weight native adapters actually ran in Phase00.

## SQLite, transactions, memory and project isolation

Unified authority is `BrainSQLiteStore`, normally brain/data/db/brain.db. Per-connection foreign keys, WAL, busy timeout and transaction contexts provide rollback/close semantics. Tables include projects, decisions, research sources, tasks/checkpoints, chat turns and FTS/revisions. Typed MemoryManager records add validation and indexing; corrections use BEGIN IMMEDIATE and preserve identity/creation time while updating revisions and superseded copies. Delete/index maintenance is atomic logical deletion, not secure erasure of WAL/backups. SQL values and project predicates are parameterized.

ProjectMemory, migrations and toon_codec keep SQLite authoritative; TOON is context/cache/serialization/migration material. Verified task recall excludes payloads and observed instructions. brain/coding/code_cache.py verifies bounded source snapshots, identity/hash and scope before recall; stale entries are pruned/rebuilt. Retrieval is bounded lexical search, not another neural model.

Current task journal/recovery is project-scoped. A disposable probe nevertheless reproduced an older public `save_task` upsert defect: saving an existing task ID while naming project b changes title/status of project a's task. `get_latest_checkpoint(task_id)` is also unscoped. Current Core uses scoped stage/history APIs, so this is a compatibility API defect rather than proof of current Core exploitation. Legacy memory/store.py/manager.py use a separate shared-connection SQLite store and asynchronous extraction; they are not automatically migrated into Core. No private database contents were read or modified by these probes.

## File security, error handling and resources

tools/strict_write.py validates schema, safe relative paths, payload size, target/hash and single-use expiring approvals. It rejects absolute/device/ADS/traversal/protected paths. windows_write.py pins ancestor handles, rejects reparse points/multiple hard links, verifies same-volume canonical identity and prior file version, then uses transactional NTFS writing with cancellation-before-commit, byte verification and rollback of uncommitted work. Failure is fail-closed. TxF availability remains a Windows/filesystem compatibility dependency, not a portable guarantee.

Strict tests cover wrong target, approval replay, overwrite, cancellation and rollback. Native junction test passed; symbolic-link fixture skipped for privilege1314. These are different facts. Legacy tools/files.py registers write_text_file without confirmation; direct registry dispatch wrote a disposable file. That route remains a release risk while strict/unified defaults are off. patch_engine.py also has a trusted reviewed-replacement API and SafeToolRunner. A harmless shell-chain probe confirmed prefix matching plus shell=True admits chained commands; source search found no production SafeToolRunner caller beyond definition/export. Do not adopt it as a model-facing authorization boundary.

Optional computer controller verifies approved window/control identity and cancellation. A disposable native button fixture passed, which is not acceptance of the four assistant GUIs.

Core boundaries classify failures; UI loops often broadly catch/display errors, and compatibility/background/logger paths sometimes swallow exceptions. Bounded redacted strict telemetry is not durable security auditing. Later work should add correlation/redaction and preserve unknown-commit/storage failures distinctly from model failures. `close_application` retains a closed global host, a same-process reopen risk not live-reproduced here.

profiles/budget/monitor provide thread/context/output caps, available-RAM reserve, idle unload and managed model leases. LOW-END uses two model threads/context1024; estimates remain admission heuristics. Parent/child RSS and private commit are separately recorded in the baseline. Neither installed RAM nor sampled RSS alone is a target-hardware guarantee.

## Duplication candidates and release truth

Retain overlapping legacy Agent/Orchestrator versus Core workflow, legacy memory versus scoped store, provider/Ollama/direct/supervised inference, old neural demo versus active T1, and JARVIS aliases. SafeToolRunner/old demo lack established active production use, but are not proven safely deletable. Optional voice/browser packages are unnecessary for a minimal text deployment yet support existing optional features; propose groups rather than removal. Root manual tests have live/import side effects. Nothing was deleted.

Phase07 remains **IMPLEMENTED — TARGET HARDWARE VERIFICATION PENDING**. G6 requires actual i3-1215U/8GB hardware and remains blocked. Phase08 is planning only/not started. Development-host timing closes neither gate. Historical Phase06 capability was T1 0/5 and Qwen3/5; this audit makes no new capability claim.

Recommended Phase01: explicit unified-route/authorization rollout and compatibility plan plus reproducible minimal dependencies. Preserve both model backends and stores. This is a recommendation only; Phase00 stops without implementation.
