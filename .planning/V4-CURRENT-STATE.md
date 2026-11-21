# V4 current state — 2026-11-22

Active milestone: V4-PHASE-04-CLOSURE, C01 native cleanup diagnostics.
Git: codex/v4-phase00-audit, ee38cf7043c1d23a21a0c163ac72b94807888c7d. Seven pre-existing untracked user files preserved.
Verified: prior ordinary448pass/1skip/6deselected/45subtests and focused131pass; actual T1/storage evidence remains valid for unchanged memory/model paths.
Open: original two native cleanup failures lack native-stage evidence. PARTIAL gate retained. Phase02 contained PASS history reconciled by FINAL_ACCEPTANCE_V4; standalone02.5 formal acceptance unresolved;03PASS;00.6optional profiles partial.
Plan C01: add bounded per-owner cleanup stage/error/elapsed diagnostics without private paths/error text; fault-test and finite stress. Preserve ownership/capacity on failure. C02-C04: unchanged thresholds/deadlines, run ordinary regression/resource/security/storage profiles. C05: record acceptance and Phase05 plan only.
Next: instrument cleanup and run targeted fault tests. No dependency changes, no production defaults or model changes.

Completed closure checkpoint: supervisor diagnostics + fault regression, ordinary448pass/1skip/6deselected/45subtests23.10s, worker29pass, stress5pairs pass. Evidence docs/v4/PHASE_04_CLOSURE_EVIDENCE.json. PARTIAL retains exact original native cause; next capture retained cleanup_diagnostic under bounded reproduction. Phase05 plan only, no implementation approval. Changed: brain/worker_supervisor.py, tests/test_v4_worker_supervision.py, closure docs/evidence and GSD state/plan.
