---
phase: v3.1-openjarvis-study
plan: 01
type: execute
wave: 1
depends_on: []
files_modified: [docs/SHALINI_OPENJARVIS_ARCHITECTURE_COMPARISON.md, .planning/OPENJARVIS-V3.1-STUDY.md]
autonomous: false
must_haves:
  truths:
    - "Study cites pinned upstream source and preserves the current Core and GSD milestone."
    - "Only an explicitly approved first implementation milestone may change production behavior."
---

# OpenJarvis study and approval checkpoint

<task type="auto">
  <name>Inspect, compare and document pinned upstream source</name>
  <files>docs/SHALINI_OPENJARVIS_ARCHITECTURE_COMPARISON.md</files>
  <action>Inspect the pinned source, dependencies and license against the local audit evidence, and propose one reversible P0 pilot.</action>
  <verify>Record exact source references, no upstream code reuse and the untouched SHALINI regression baseline.</verify>
  <done>Comparison delivered. No production integration without user approval.</done>
</task>

OpenJarvis reference `b3b7f07efda4ea30fe61f25309d4af5b9dba5c34`. SHALINI baseline `e61ebb8c7a9b5e0d28bb0a2f2817af65037e8290`. The installed GSD CLI confirmed the active milestone is still v3.0. Existing phase records and audit artifacts stay in place.

| Step | Status | Evidence |
| --- | --- | --- |
| Inspect and compare | VERIFIED | Source-only checkout and [component-by-component comparison](../docs/SHALINI_OPENJARVIS_ARCHITECTURE_COMPARISON.md) |
| Plan | READY FOR REVIEW | Explicit-root, exact-target authorization for one writer with a reversible opt-in flag |
| Implement and integration-test | AWAITING APPROVAL | No production changes. Baseline 33 targeted and six rebrand checks passed. Proposed integration overhead is unmeasured. |

If approved, first map model-facing call sites and explicitly scope the opt-in writer. Require denial and no side effect under missing approval, wrong target, changed destination and cancellation. Test successful verification and rollback. Measure both flag settings on the available host. Revert the scoped change or disable the pilot if regression or boundary evidence fails. Preserve Qwen, T1 and SQLite throughout.
