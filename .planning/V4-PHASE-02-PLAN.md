---
phase: v4-02
plan: 01
type: execute
wave: 1
depends_on: []
files_modified: [brain/contracts, brain/request_events.py, tools/strict_write.py, tests, docs/v4, .planning/STATE.md, .planning/ROADMAP.md]
autonomous: true
must_haves:
  truths:
    - "Admitted requests have bounded, attributable lifecycle/events and one terminal outcome."
    - "Cancellation never grants authority, replays work or hides unsettled effects."
    - "Existing services/defaults remain intact; legacy interruption limits remain explicit."
---

Baseline c5389046159d24b7fa85ccdbbd3dab58116420d5, codex/v4-phase00-audit; preserve seven pre-existing untracked user files. Read Phase01 docs/acceptance and00.5 consent/tests. No models/training/native inference/package/default changes. ContextVar notifications are observational before native mutation; strict gate retains all decisions.

<task type="auto">
  <name>02.1 Inspect and specify lifecycle</name>
  <files>CoreHost, phase01 adapters, task journals, registry, strict/native writer</files>
  <action>Map entries, locks, side-effect/cancellation boundaries and explicit unresolved operations.</action>
  <verify>Pin baseline/fingerprint and record existing/proposed lifecycle.</verify>
  <done>Reuse Core/model/memory/tools and authoritative SQLite.</done>
</task>
<task type="auto">
  <name>02.2 Implement bounded coordination</name>
  <files>Lifecycle types/runtime, SQLite claims, pre-effect notifications</files>
  <action>Enforce legal states, FIFO eligible scheduling, caps, stable IDs, duplicate claims, bounded streams and settling shutdown.</action>
  <verify>Test queue/resource/cancel/consent races and terminal uniqueness deterministically.</verify>
  <done>No automatic effect replay or unsafe legacy fallback.</done>
</task>
<task type="auto">
  <name>02.3 Verify, measure and document</name>
  <files>Tests/benchmark, six reports, GSD and defect updates</files>
  <action>Run constrained regression and model-free orchestration measurements on actual host.</action>
  <verify>Record exact passes/skips/exclusions and unsettled legacy limitations.</verify>
  <done>Commit honest PASS/PARTIAL/BLOCKED and stop before03.</done>
</task>
