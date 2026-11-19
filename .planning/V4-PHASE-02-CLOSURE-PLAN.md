---
phase: v4-02
plan: 04
type: execute
wave: 1
depends_on: []
files_modified: [brain/contracts, tests, docs/v4, .planning/STATE.md, .planning/ROADMAP.md]
autonomous: true
must_haves:
  truths:
    - "Execution intent is durable before native mutation and uncertainty survives restart."
    - "Legacy reconciliation moves only definite records to bounded permanent tombstones."
    - "Finite adoption requires explicit operator approval and a validated backup."
---

Verified19e72e789f62b49cfaddfdbce111298249237e60, codex/v4-phase00-audit, seven user files excluded. No defaults/production DB/models/packages changed. Read current protocol, acceptance and blocking/security inventory; preserve native authorizer.

<task type="auto">
  <name>02.10 Inspect closure boundaries</name>
  <files>Prior reports/source, host/provider/input/tool paths and GSD</files>
  <action>Inventory blockers and define reconciliation/rollout irreversible boundary.</action>
  <verify>Read-only production ledger inventory; explicit operator policy.</verify>
  <done>No unsafe process/thread termination or fabricated containment.</done>
</task>
<task type="auto">
  <name>02.11 Implement bounded closure controls</name>
  <files>Claims, runtime, rollout and narrow fallback contracts</files>
  <action>Add durable side-effect intent, safe legacy tombstones, preflight/backup/opt-in and read-only fallback.</action>
  <verify>Native, concurrent, migration, corruption, shutdown and fallback fault tests.</verify>
  <done>No uncertain replay, destructive restore or generic mutation fallback.</done>
</task>
<task type="auto">
  <name>02.12 Verify and document closure</name>
  <files>Regression, performance, eight closure reports and tracking</files>
  <action>Run locked CPU profile and report exact tests/host measurements.</action>
  <verify>Review diff, preserve history and commit honest acceptance.</verify>
  <done>STOP after02;03 remains unstarted.</done>
</task>
