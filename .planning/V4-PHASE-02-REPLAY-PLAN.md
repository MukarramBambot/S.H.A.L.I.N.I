---
phase: v4-02
plan: 03
type: execute
wave: 1
depends_on: []
files_modified: [brain/contracts, tests, docs/v4, .planning/STATE.md, .planning/ROADMAP.md]
autonomous: true
must_haves:
  truths:
    - "Expired identities cannot execute again after bounded terminal retention."
    - "Active/uncertain outcomes and legacy tombstones remain pinned."
    - "Cancellation containment stays explicit; no Phase03 before review."
---

Baseline629ca76676461d7cd9e5ab3b9eb825b396f17d46; codex/v4-phase00-audit. Seven user-owned untracked files preserved. Standard library only; no model/default/production-route changes.

<task type="auto">
  <name>02.7 Inspect and map gated roadmap</name>
  <files>00-02 acceptances, contracts, native authorization, dependencies, state and defects</files>
  <action>Trace existing host/model/memory/tools and verify current gate; classify cancellation and retention risks.</action>
  <verify>Write implementation map and precise replay protocol before source edits.</verify>
  <done>Reuse existing services; retain historical statuses and evidence.</done>
</task>
<task type="auto">
  <name>02.8 Implement replay-safe retention</name>
  <files>Existing SQLite claims implementation, coordinator integration, tests</files>
  <action>Add opt-in signed finite admission identity, operation fingerprints, scoped claims, atomic migration and safe cleanup; pin uncertainty.</action>
  <verify>Test expiry replay after pruning/restart, corruption/lock/capacity, schema rollback, token tampering and native write safety.</verify>
  <done>No expiry of active/uncertain records or new authorization grants.</done>
</task>
<task type="auto">
  <name>02.9 Verify and report gate</name>
  <files>Tests, benchmark, replay reports and GSD</files>
  <action>Run full available nontraining Core regression, security checks and actual-host overhead probes.</action>
  <verify>Record exact counts, limitations and PASS/PARTIAL/BLOCKED; review and commit intended files.</verify>
  <done>Stop after02; further roadmap remains unstarted.</done>
</task>
