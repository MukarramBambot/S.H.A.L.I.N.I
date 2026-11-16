---
phase: v3.1-02
plan: 01
type: execute
wave: 1
depends_on: [v3.1-openjarvis-study]
files_modified: [brain/agent.py, config.py, tools/registry.py, tools/strict_write.py, tools/windows_write.py, tests/test_strict_write.py, docs/SHALINI_BRAIN_V3_1_PHASE_02_SECURITY.md]
autonomous: true
must_haves:
  truths:
    - "Opt-in model-facing writer requires scoped single-use consent and fails closed."
    - "Actual Windows transaction and legacy dispatch behavior are verified with disposable data."
---

<task type="auto">
  <name>Enforce exact-operation consent for the legacy model writer</name>
  <files>Legacy agent, existing tool registry, strict writer and Windows I/O adapter</files>
  <action>Validate inputs before preview, bind the trusted root and destination state to consent, and commit with a local NTFS transaction. Never fall back on an authorization or filesystem error.</action>
  <verify>Test scope, cancellation, expiry, rollback, concurrent replacement and actual agent dispatch. Run the existing regressions and measure the pilot on this host.</verify>
  <done>Record measured results and limitations. Keep the earlier V3 roadmap and state history intact.</done>
</task>
