---
phase: v4-02
plan: 02
type: execute
wave: 1
depends_on: []
files_modified: [brain/contracts/lifecycle.py, brain/contracts/lifecycle_runtime.py, tests, docs/v4, .planning/STATE.md, .planning/ROADMAP.md]
autonomous: true
must_haves:
  truths:
    - "Blocking interrupt hooks cannot occupy deadline/caller threads."
    - "Cancellation and settlement have a single publication boundary."
    - "No unsafe thread/process kill, side-effect replay or authorization bypass."
---

Baseline a90442a46d5c249da9c8123910e46a519e5b146b on codex/v4-phase00-audit. Seven original untracked files preserved. Original Phase02 evidence retained. No packages/models/default changes.

<task type="auto">
  <name>02.4 Inspect and classify</name>
  <files>Existing02/01/00.5/00.6 reports, runtime/adapters/host, registry and native writer</files>
  <action>Trace cancellation and classify blocking work; evaluate process isolation without exposing side effects.</action>
  <verify>Document call graph, source/function matrix and unresolved scope.</verify>
  <done>Retain original history and explicit limitations.</done>
</task>
<task type="auto">
  <name>02.5 Harden existing coordinator</name>
  <files>lifecycle.py, lifecycle_runtime.py, fault tests</files>
  <action>Bound interrupt-hook lane, linearize settlement, bound SQLite lock waits, validate stream order and clean failed startup.</action>
  <verify>Run deterministic cancellation/concurrency/SQLite/startup faults.</verify>
  <done>No extra generic executor, native kill or permission mechanism.</done>
</task>
<task type="auto">
  <name>02.6 Verify final acceptance</name>
  <files>Reports, evidence, benchmark, tracking and defects</files>
  <action>Run nontraining regression, compatibility checks and comparable host measurements.</action>
  <verify>Record exact results and scoped PARTIAL acceptance; commit.</verify>
  <done>Stop before Phase03.</done>
</task>
