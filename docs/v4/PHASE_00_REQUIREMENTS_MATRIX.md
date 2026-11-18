# Phase 00 requirements-to-code matrix

Baseline bba22456763a8e28a1e6a2562f711a500c1edae4, 2026-11-19. PASS means the audit requirement was fulfilled, not subsystem release readiness.

| Requirement | Source | Evidence / disposition |
|---|---|---|
| Checkout, history, GSD, safe branch | Git; .planning/STATE.md, ROADMAP.md, V4 plan | PASS; branch created; seven user files preserved. |
| Terminal | main.py -> application_session | PASS trace; unified routing regression; no physical rerun. |
| Dashboard | shalini_dashboard.py API | PASS lazy session/progress/close trace; prior human evidence historical. |
| HUD | shalini_hud.py API | PASS session/front-end/close trace. |
| Overlay | shalini_overlay.py | PASS background/Tk/pending/session/quit trace. |
| CoreHost and structured routing | brain/application.py, request.py, core.py | PASS unified application/lifecycle regression. |
| Default versus opt-in | config.py; application_session | Core=false/strict=false/orchestrator=true; OPEN V4-001. |
| Native backend compatibility | inference/interface.py, model_manager.py, shalini_t1_backend.py, llama_backend.py | PASS existing-weight CPU load/generate/stream/cancel/rebuild both backends. |
| Core versus model | core.py vs transformer/ and research/ | PASS; T1 25,824 parameters; T2 specification; no training. |
| SQLite memory/FTS/context | knowledge/*; coding/code_cache.py | PASS current scoped tests and disposable integrity check. |
| Permissions/schema/wrong target | tools/registry.py, strict_write.py, windows_write.py | PARTIAL security readiness: strict tests pass, legacy bypass V4-001, skip V4-006. |
| Lifecycle/verification/recovery | cognition/task_state.py, workflow.py; Core.recover_task | PASS current task/workflow tests; completed versus verified distinguished. |
| Cancellation/deadlines | CoreHost, TaskRun, native adapters/writer | PASS bounded native tests; legacy gap V4-007. |
| Transactions/project isolation | sqlite_store.py, memory_manager.py, windows_write.py | Current scoped tests pass; compatibility collision V4-004 reproduced. |
| Errors/logging | Core.submit; UI catches; writer telemetry; legacy background memory | Source reviewed; OPEN diagnostic risk V4-008. |
| Tests/resources | 13 explicit modules, rebrand, tests.phase07_benchmark | 122 executed:121 pass/1 skip; six rebrand pass; measured actual host. |
| Symlink/reparse/rollback | strict writer/native transaction tests | Junction and rollback pass; symlink1314skip remains unverified. |
| Dependencies/duplicates/dead-code candidates | requirements.txt; legacy modules; SafeToolRunner | Inventory complete; V4-003/005/012; no deletions. |
| Prior G6/Phase08 | Phase07 acceptance; STATE/ROADMAP; master audit | G6 BLOCKED actual target unavailable; Phase08 planning/unstarted. |
| Behavioral preservation/checkpoint | codex/v4-phase00-audit, documentation-only diff | PASS; no runtime edits/training/model replacement. |
| Stop after Phase00 | acceptance and GSD | PASS; Phase01 recommended only. |

See [trace](PHASE_00_REPOSITORY_AUDIT.md), [baseline](PHASE_00_BASELINE_TESTS.md), [defects](PHASE_00_DEFECT_REGISTER.md), [acceptance](PHASE_00_ACCEPTANCE.md). Physical GUI/i3/voice are never substituted with fixtures. Six training-dependent tests were excluded under the explicit no-training constraint.
