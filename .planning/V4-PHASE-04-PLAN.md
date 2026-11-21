---
phase: v4-04
plan: 01
type: execute
wave: 1
depends_on: []
files_modified: [brain/contracts/memory.py, brain/knowledge/context_store.py, brain/knowledge/context_service.py, brain/contracts/lifecycle_runtime.py, brain/contracts/model_backend.py, brain/contracts/failure_policy.py, tests, docs/v4, .planning]
autonomous: true
must_haves:
  truths:
    - "Private memory reuses the Brain database and requires bound trusted consent."
    - "Indexed retrieval and exact T1 context budgets preserve provenance and deletion."
    - "Existing lifecycle/replay/model ownership remain authoritative; no Phase05."
---
<task type="auto"><name>04.1 Audit and baseline</name><files>Reports/legacy and scoped memory/SQLite/context/lifecycle</files><action>Distinguish256query window from storage; inspect prior security and reproduce401tests.</action><verify>Source audit and exact baseline evidence.</verify><done>Preserve old records and seven user files.</done></task>
<task type="auto"><name>04.2 Implement secure bounded memory/context</name><files>Typed contracts, additive store, consent/session service and core bridge</files><action>Reuse database/permissions/claim journal/model manager; implement revisioned CRUD, indexes/FTS fallback, expiry and exact context.</action><verify>Deterministic privacy/transaction/restart/fault tests plus genuine T1 context and permitted history.</verify><done>No new model/database server or automatic personal-memory promotion.</done></task>
<task type="auto"><name>04.3 Verify and commit</name><files>Tests/benchmark/eight reports/GSD/defects</files><action>Run regression, security, real model and bounded dataset measurements.</action><verify>Truthful gates, limitations and exact evidence.</verify><done>Commit intended work; STOP before05.</done></task>
