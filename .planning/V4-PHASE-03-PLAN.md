---
phase: v4-03
plan: 01
type: execute
wave: 1
depends_on: []
files_modified: [brain/contracts/model_backend.py, brain/backends, brain/contracts/lifecycle_runtime.py, brain/contracts/failure_policy.py, tests, docs/v4, .planning]
autonomous: true
must_haves:
  truths:
    - "T1 is explicit and truthful; no external model fallback or training."
    - "Existing scheduler admission, replay and authorization remain mandatory."
    - "Pinned safe snapshots and bounded model ownership preserve cancellation guarantees."
---
<task type="auto"><name>03.1 Audit and reproduce</name><files>Reports/roadmap/native T1/tokenizer/checkpoint/resources</files><action>Verify own02.5task criteria, actual capabilities and baseline.</action><verify>346baseline passes; trusted local artifact/runtime inventory.</verify><done>Existing Phase03 authorization applied; no Phase04.</done></task>
<task type="auto"><name>03.2 Implement secure opt-in backend service</name><files>Versioned contracts, registry/config, manager and T1 adapter</files><action>Reuse existing coordinator/lease/native T1/safe NTFS checks.</action><verify>Deterministic contract/security/stream/resource/recovery faults and actual trained-weight inference.</verify><done>No unused framework or production-default change.</done></task>
<task type="auto"><name>03.3 Verify and commit</name><files>Tests/benchmark/nine reports/GSD/defect register</files><action>Run full regression and separate real T1 probe, compare equivalent metrics.</action><verify>Truthful artifact/runtime/hardware limitations and acceptance.</verify><done>Commit intended work; STOP before04.</done></task>
