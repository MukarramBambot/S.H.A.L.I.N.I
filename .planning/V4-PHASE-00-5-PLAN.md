---
phase: v4-00-5
plan: 01
type: execute
wave: 1
depends_on: []
files_modified: [tools, brain/agent.py, tests, docs/v4]
autonomous: true
must_haves:
  truths:
    - "Legacy filesystem mutations fail closed at their public execution boundary."
    - "Existing strict authorization is reused and routing defaults are preserved."
    - "Remaining reachable critical bypasses prevent overall acceptance."
---

Baseline verified: 3a4da7fe98d7a8076e72766080ffe71782d17410, codex/v4-phase00-audit. Preserve seven pre-existing user files. No training or native inference. Tests use existing pytest and disposable roots; model responses are fixtures.

<task type="auto">
  <name>00.5.1 Inspect and scope authorization</name>
  <files>Phase00 artifacts, configuration, Agent, registry and filesystem/control APIs</files>
  <action>Verify audit fingerprint and trace model-facing and trusted internal mutation paths.</action>
  <verify>Record remaining critical reachability separately from the writer fix.</verify>
  <done>Reuse strict WriteContext and approval instead of creating a second service.</done>
</task>
<task type="auto">
  <name>00.5.2 Enforce filesystem boundary</name>
  <files>tools/files.py, tools/registry.py, tools/strict_write.py, brain/agent.py</files>
  <action>Remove unguarded writer; isolate all unsupported registered mutations at direct/dispatch boundaries; retain reviewed read-only operations and classify errors.</action>
  <verify>Test direct, registry, Agent and strict authorized entry points.</verify>
  <done>Absent, forged, mismatched and cancelled consent cannot mutate filesystem targets.</done>
</task>
<task type="auto">
  <name>00.5.3 Verify and document</name>
  <files>tests and five security deliverables plus appended GSD/defect history</files>
  <action>Run pytest security and constrained regression; exclude training and native inference.</action>
  <verify>Record exact failures, exclusions and unverified Windows cases.</verify>
  <done>Commit scoped remediation, report honest acceptance, stop before00.6/01.</done>
</task>
