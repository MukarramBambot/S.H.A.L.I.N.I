---
phase: v4-00
plan: 01
type: execute
wave: 1
depends_on: []
files_modified: [docs/v4, .planning/STATE.md, .planning/ROADMAP.md]
autonomous: true
must_haves:
  truths:
    - "The V3.1 runtime and existing user work are preserved."
    - "The audit distinguishes Core orchestration from neural model execution."
    - "Training and the next implementation phase remain outside Phase 00."
---

Starting checkpoint `bba22456763a8e28a1e6a2562f711a500c1edae4` on `master`. Created `codex/v4-phase00-audit` from that checkpoint with seven pre-existing untracked files preserved. The installed GSD CLI was located and inspected. The audit uses code inspection, existing tests and bounded inference with existing local weights. Six training-dependent tests are excluded by the user's no-training constraint. Scratch stores, scripts and logs use a new temporary directory. Model files, user databases and runtime defaults stay intact.

<task type="auto">
  <name>00.1 Repository and compatibility recovery</name>
  <files>Git, manifests, entry points, GSD and historic reports</files>
  <action>Inventory the checkout, preserve user work and establish the audit branch.</action>
  <verify>Record branch, commit, untracked inventory and actual host.</verify>
  <done>The baseline and inherited release gates are documented.</done>
</task>

<task type="auto">
  <name>00.2 Request and trust-boundary trace</name>
  <files>CoreHost, Brain Core, inference, storage, permissions and four interfaces</files>
  <action>Trace active and legacy routes, error handling, transactions, cancellation and isolation.</action>
  <verify>Map each requirement to implementation and test evidence.</verify>
  <done>Record confirmed defects and compatibility risks without changing runtime behavior.</done>
</task>

<task type="auto">
  <name>00.3 Baseline verification</name>
  <files>Existing test suites and inference benchmark scripts</files>
  <action>Execute the non-training regression subset, compatibility checks and bounded existing-weight inference.</action>
  <verify>Record exact test IDs, exclusions, failures, skips and resource samples.</verify>
  <done>Results are reproducible and hardware labels match the actual machine.</done>
</task>

<task type="auto">
  <name>00.4 Audit handover</name>
  <files>Five docs/v4 reports and GSD verification</files>
  <action>Publish the source matrix, prioritized defects, acceptance and recommended next-phase scope.</action>
  <verify>Check the diff, covered-file fingerprint and preserved runtime hashes.</verify>
  <done>Commit the audit checkpoint and stop before Phase 01.</done>
</task>
