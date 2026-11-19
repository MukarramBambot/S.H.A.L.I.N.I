# Phase02 acceptance — PARTIAL

Implemented and tested the opt-in typed lifecycle, bounded coordinator, session/project separation, structured streaming, duplicate claims, sanitized errors and cooperative cancellation using existing services. Supported cooperative paths pass. Hard interruption of uninterruptible legacy/provider/input/I/O remains open; therefore broad cancellation/shutdown acceptance is PARTIAL, not PASS.

Final clean regression:211passed,1Windows privilege skip,6training deselected,45subtests passed in11.44seconds;22 lifecycle cases included. Five StageA neural cases uncollected. Six rebrand checks and locked-environment pip check passed. Exact commands/cases and benchmark results are adjacent JSON artifacts. No actual neural inference, GUI/voice/LiveKit or physical i3 tests ran in this phase.

Source changes: brain/contracts/lifecycle.py; brain/contracts/lifecycle_runtime.py; brain/request_events.py; tools/strict_write.py. Added tests/test_v4_lifecycle.py and tests/phase02_benchmark.py. Documentation includes the six requested Phase02 reports, two evidence JSON files, appended defect records and GSD plan/state/roadmap/verification. Seven pre-existing untracked user files are excluded from staging. No original test source, dependencies, weights, configs, default routes or existing contracts changed.

Security: native consent and single-use approvals remain authoritative.18 unsupported mutations blocked;8 reviewed reads usable. Late approved consent after cancellation cannot commit. Committed/uncertain facts survive late failure; no automatic tool retry/rollback/replay. No new reachable authorization bypass found in the reviewed/tested routes.

Resource results on Core5/16GB only: managed fixture dispatch median12.3141ms, event3.000us, state1.025us, cooperative cancellation5.49855ms, observed idle RSS+160KiB and private+176KiB. These are bounded fixture measurements including real SQLite, not target i3 or neural performance.

Open gates: V4-007 hard legacy cancellation/shutdown; lifetime duplicate retention capacity refusal; underlying synchronous I/O timeout limits; borrowed service ownership/cleanup; no hard RSS guarantee. Existing optional dependency/platform gates, isolated legacy task/shell follow-ups, privileged symlinks, physical Phase07 G6 and Phase08 release remain open. Unified routing stays opt-in pending separately authorized Phase09 acceptance.

Phase03 readiness: conditional design input only; not authorized or started. Resolve or explicitly scope the legacy hard-cancellation gate before claiming complete lifecycle acceptance. Stop after Phase02. Commit identifier is recorded in Git and the final response (avoids a self-referential document hash).


Baseline: `c5389046159d24b7fa85ccdbbd3dab58116420d5`, branch `codex/v4-phase00-audit`, 2026-11-19. Phase01 covered fingerprint matched `v2:sha256:aa9870b9dad51047c218a2636347e1777558ba929bc124d0d8adcfe951b9fc6b` before updating tracking. Phase00.5 authorization acceptance remains applicable; Phase00.6 is PASS only for its minimal Windows CPU profile. No new dependency, model download, training, native inference, production routing change or Phase03 work.


## Completion addendum (2026-11-19)

Historical evidence above preserved. Current implementation/acceptance is documented in [final acceptance](PHASE_02_FINAL_ACCEPTANCE.md):223pass/1skip/6deselected,45subtests;0failed. Bounded interrupt lane, atomic terminal settlement,50ms claim lock waits, validated incoming stream order and startup cleanup added. Four default owned threads. Overall PARTIAL; no universal hard interruption, Phase03 not started. Original JSON remains unchanged; completion evidence stored separately.
