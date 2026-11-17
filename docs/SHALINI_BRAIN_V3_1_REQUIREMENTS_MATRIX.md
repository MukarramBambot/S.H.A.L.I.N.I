# Brain V3.1 requirements and evidence

| ID / phase | Component and expected behavior | Source and checks | Evidence and status | Severity / remaining action |
| --- | --- | --- | --- | --- |
| ARC-01 / 01 | Pin architecture comparison and delimit adoption | OpenJarvis comparison, `brain/inference/interface.py`, `brain/application.py` | VERIFIED. Local pinned comparison and Core ownership reviewed. | — |
| SEC-02 / 02 | Exact NTFS scope, consent, cancellation and rollback | `tools/strict_write.py`, `tests/test_strict_write.py` | VERIFIED for the opted-in writer. Native junction rejection passed. | P2 symlink fixture needs authorized privileges. |
| CFG-02 / 02–03 | Release entry uses the audited text policy | `config.py`, `brain/application.py`, unified app regression | PARTIALLY IMPLEMENTED. The default selects the legacy path. The audited path is available through explicit settings. | P1 for release defaults. |
| APP-03 / 03 | Shared text Core, explicit model identity and safe cancellation | `main.py`, three GUI launchers, `tests/test_unified_application.py`, Phase 07 probes | VERIFIED for unified text operation. | Cold GUI latency remains variable. |
| TASK-04 / 04 | Bounded typed plans, observed evidence and inspection-only restart | `brain/cognition/workflow.py`, `brain/core.py`, `tests/test_phase04_workflow.py` | VERIFIED for supported operations. | Arbitrary autonomous planning is outside the typed plan contract. |
| MEM-05 / 05 | SQLite scope, TOON, correction, deletion, cache and exact budgets | `brain/knowledge`, `brain/coding/code_cache.py`, Phase 05 regressions | VERIFIED for the exercised paths. Retrieval and generated truth are scored separately. | Logical deletion scope retained. |
| T1-06 / 06 | Checkpoint, tokenizer and self-owned model execution | `brain/transformer`, `tests/test_shalini_t1.py`, native lifecycle test | VERIFIED for research inference and training recovery. | General language ability remains limited. |
| RES-07 / 07 | Lease, native child cleanup, live memory admission and tested profile | `brain/resources`, `brain/inference/windows_job.py`, Phase 07 regression and lifecycle script | VERIFIED on the development host. | P2 cold runtime cost. |
| DEV-07 / 07 | Run acceptance on physical i3-1215U / 8 GB Windows hardware | Phase 07 PowerShell instructions and benchmark scripts | BLOCKED. Development JSON has no target results. | P1 release gate. |
| VOICE-08 / 08 | Keep deferred speech out of the text release | Existing voice launchers, Phase 03 evidence | DEFERRED. Legacy components exist. | No voice changes or live speech tests in this audit. |
| REL-08 / 08 | Integrated release, target acceptance and manifest | [Planned verification](SHALINI_BRAIN_V3_1_PHASE_08_ACCEPTANCE.md) | BLOCKED at the Phase 07 boundary. | P1 dependency on DEV-07. |
