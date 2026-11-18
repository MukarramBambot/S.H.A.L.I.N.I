---
phase: v4-01
plan: 01
type: execute
wave: 1
depends_on: []
files_modified: [brain/contracts, tests/test_v4_contracts.py, tests/v4_doubles.py, tests/v4_budget_plugin.py, docs/v4, .planning/STATE.md, .planning/ROADMAP.md]
autonomous: true
must_haves:
  truths:
    - "Versioned contracts reuse current services and preserve strict mutation authorization."
    - "Explicit model selection cannot silently escape SHALINI-only mode."
    - "Existing launch defaults and APIs remain unchanged through Phase09."
---

Verified baseline75d2137a18ccfdb5b96f55cd76e74827d4fb11bd. Read00/00.5/00.6 acceptance; current registry still isolates unsupported mutations. Optional deployment gates remain blocked, not critical tool bypasses. Preserve seven user files. No training/download/native inference, packages or defaults changed.

<task type="auto">
  <name>01.1 Boundary and contract design</name>
  <files>CoreHost/request, inference, SQLite memory, tool/permission/resource implementations</files>
  <action>Specify versioned types/protocols and map logical packages to existing owners.</action>
  <verify>Document identity trust, thread/stream ownership, compatibility and mandatory authorization.</verify>
  <done>No duplicate runtime/storage/permission services introduced.</done>
</task>
<task type="auto">
  <name>01.2 Compatibility adapters and injection</name>
  <files>brain/contracts and deterministic test doubles</files>
  <action>Adapt current host/backend/memory/budgets/strict permissions, with fail-closed legacy compatibility.</action>
  <verify>Exercise no-fallback selection, cancellation/deadlines, mutation denial and scoped consent.</verify>
  <done>Old callers remain unchanged; new boundary is opt-in Python composition.</done>
</task>
<task type="auto">
  <name>01.3 Verify and stop</name>
  <files>contract tests, five Phase01 reports, GSD records</files>
  <action>Run contracts and constrained existing regression in locked clean CPU environment.</action>
  <verify>Record exact outcomes, exclusions and unresolved deployment/hardware limits.</verify>
  <done>Commit Phase01 checkpoint; stop without next-phase work.</done>
</task>
