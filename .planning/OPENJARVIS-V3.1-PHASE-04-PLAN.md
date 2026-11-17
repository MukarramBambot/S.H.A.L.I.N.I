---
phase: v3.1-04
plan: 01
type: execute
wave: 1
depends_on: [v3.1-03]
files_modified: [brain/core.py, brain/cognition/task_state.py, brain/cognition/workflow.py, brain/knowledge/sqlite_store.py, brain/application.py, config.py, tests/test_phase04_workflow.py]
autonomous: true
must_haves:
  truths:
    - "Only explicit text requests execute a bounded validated workflow."
    - "Each protected step uses fresh trusted consent and records evidence without reusable approval data."
    - "Restart inspection never replays a side effect."
---

## Baseline audit

At `3b64b86aaa6c50467fd9ff759719989009937f76`, the four text launchers share `CoreHost` and `BrainRequest`. The Core owns deadlines, cancellation and a SQLite stage journal. The cognitive controller plans advisory chat and retrieval. The typed file routes reuse the Phase 02 NTFS writer and scoped native reads, and model output on text surfaces cannot submit a write. SQLite project memory and CodeCache are existing providers. The missing pieces are executable validated multi-step plans, enforced step transitions, evidence per step and atomic task identity claims. The existing journal can append a failure stage after a duplicate-ID claim fails; Phase 04 closes that gap. Voice remains deferred.

<task type="auto">
  <name>04.1 — Contracts and state transitions</name>
  <files>TaskRun and workflow contracts</files>
  <action>Keep existing chat states compatible and validate explicit workflow transitions.</action>
  <verify>Reject illegal transitions and duplicate task identities.</verify>
  <done>Deterministic typed plan and step outcomes use the shared Core.</done>
</task>

## Acceptance

2026-11-17. All six work packages are verified in the existing text-first Core. The terminal and three native text windows passed, and journal inspection confirmed no replay. Final regression recorded 105 passes, zero failures and one permission skip. [Acceptance and limitations](../docs/SHALINI_BRAIN_V3_1_PHASE_04_ACCEPTANCE.md)

<task type="auto">
  <name>04.2–04.3 — Plan validation and authorization</name>
  <files>Brain Core, workflow validation and configuration</files>
  <action>Validate the entire ordered plan before acting. Allow only the existing scoped file routes and local calculator. Use independent consent for each write.</action>
  <verify>Reject malformed, unsupported and over-budget plans before dispatch.</verify>
  <done>Execute supported operations without model planning or automatic retries.</done>
</task>

<task type="auto">
  <name>04.4–04.5 — Evidence and restart inspection</name>
  <files>Core, workflow, SQLite journal</files>
  <action>Record redacted observations, exact read-back evidence and partial results. Inspect interrupted tasks without replay.</action>
  <verify>Exercise denial, mismatch, cancellation and uncertain commits.</verify>
  <done>Verified completion requires every step to pass its evidence check.</done>
</task>

<task type="auto">
  <name>04.6 — Integration and acceptance</name>
  <files>Application adapter, tests and GSD results</files>
  <action>Exercise terminal workflows and existing native text windows. Record timing, regression totals and unresolved gaps.</action>
  <verify>Run applicable security, application and rebrand tests.</verify>
  <done>Report Phase 05 readiness from observed acceptance evidence.</done>
</task>
