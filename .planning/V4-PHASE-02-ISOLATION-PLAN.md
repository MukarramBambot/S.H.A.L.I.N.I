---
phase: v4-02
plan: 06
type: execute
wave: 1
depends_on: []
files_modified: [brain/worker_supervisor.py, brain/inference/windows_job.py, tools, memory, brain/router.py, brain/ollama_client.py, brain/application.py, tests, docs/v4, .planning]
autonomous: true
must_haves:
  truths:
    - "Only the closed read-only file operation is disposable."
    - "Windows job ownership, bounded IPC, deadlines and tree reaping are verified."
    - "Cancellation and authorization cannot admit a fallback mutation."
---

2026-11-20. Verified bbf7bc5570352851df4ef808cb4190824d5db08e, codex/v4-phase00-audit; newer than supplied29fc602. Seven user-owned artifacts excluded. Reuse existing coordinator, Windows job wrapper, permanent/finite ledger, native authorization and locked environment. No Phase03.

<task type="auto">
<name>02.16 Inspect and classify actual operations</name><files>Existing02/prerequisite reports, four launchers, provider/memory/tool/native paths</files><action>Trace reachable A/B/C/D/E operations and reuse implementations.</action><verify>Source-referenced operation inventory with ownership and tests.</verify><done>No speculative scheduler, authority or ledger replacement.</done>
</task>
<task type="auto">
<name>02.17 Isolate disposable reads and close real remaining gaps</name><files>Existing Windows job wrapper, supervised spawned reader, registry, memory/network/browser/router</files><action>Bound IPC/concurrency/memory; prove tree cleanup; propagate cancellation and reject late work.</action><verify>Actual Windows spawned faults, blocked file/network, shutdown and security regression.</verify><done>Uncertain effects never replay; unsafe stateful operations remain owned.</done>
</task>
<task type="auto">
<name>02.18 Verify regression and measured acceptance</name><files>Tests/benchmark, seven requested reports, defect/GSD history</files><action>Run full minimal locked suite and actual-host model-free measurements.</action><verify>Record failures, skips, commands, resource limits and truthful gates.</verify><done>Commit intended changes; STOP after02.</done>
</task>
