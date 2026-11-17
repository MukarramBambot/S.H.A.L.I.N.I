# SHALINI Brain V3.1 Phase 05 acceptance

Baseline `5da598468104be43d4c04915e6e75d1e0ac13907`. Verification used disposable project roots and database copies. Phase 06 and voice development remain deferred.

## Memory architecture

```mermaid
flowchart LR
    Text["Terminal, Dashboard, HUD and Overlay"] --> Core["Brain Core and trusted request scope"]
    Core --> SQLite["SQLite WAL database"]
    SQLite --> FTS["Scoped FTS and provenance"]
    SQLite --> Journal["Authoritative Phase 04 task journal"]
    FTS --> TOON["Bounded TOON project context"]
    Source["Project source files"] --> Cache["CodeCache fingerprint validation"]
    Cache --> Core
    TOON --> Core
    Core --> Model["Qwen or T1 native token budget"]
    Journal --> Status["Read-only status and recovery"]
```

SQLite remains authoritative for typed memory, text turns, CodeCache and task checkpoints. TOON serializes project context and remains supported by the legacy file-migration path. The typed store accepts episodic, semantic and procedural records. Trusted text puts user assertions in semantic memory with explicit user provenance. Verification of that provenance does not independently establish the truth of an assertion. Chat history keeps two eligible exchanges per project and surface. Responses backed by retrieved knowledge or source excerpts are excluded from history to prevent new copies of obsolete material. Otherwise, neural responses remain unverified and stay out of factual memory. Verified task outcomes use a redacted search document backed by the journal. Failed and cancelled outcomes stay in the journal.

## Work packages

| Package | Result and evidence |
| --- | --- |
| 05.1 Architecture | Audited SQLite WAL, FTS, TOON migration, chat history, CodeCache, task journal, inference and transaction boundaries. Retained the existing stores and backends. |
| 05.2 Contracts | Preserved stable IDs, creation time, project scope and version-1 payloads. Added revision and supersession fields. The journal contributes verified workflow provenance; no training or new dependency was introduced. |
| 05.3 Retrieval | Bounded lexical retrieval uses BM25 first, then evidence source, revision time and stable ID. Whitespace-normalized duplicates of the same document type collapse. The labeled Orchid fixture ranked the expected access-label fact first and returned one copy. Both native Qwen fact probes received correct retrieval. |
| 05.4 Isolation | Project IDs remain parameterized at database boundaries. Opposing Riverbed and Mint fixtures stayed isolated through CLI restart, native prompts and all three GUI launchers. Tests covered empty or SQL-shaped scope and independent CodeCache and task scopes. |
| 05.5 Lifecycle | Explicit corrections keep the same ID and creation timestamp. Exact copies of the previous record are superseded. Forget atomically removes the record, matching copies, their superseded predecessors and derived entries. An injected failure between payload and revision writes rolled the correction back. |
| 05.6 CodeCache | Changed bytes with unchanged mtime, rename and deletion invalidated old results. Reindex produced only the new bytes. Stale pruning leaves a concurrent rebuild and other projects intact. |
| 05.7 Context budgets | Native Qwen templates and tokenizes every attempted candidate. T1 counts its UTF-8 byte tokenizer output, separators and BOS. Both reserved eight output tokens in the overflow exercise and retained the complete required prompt. |
| 05.8 Integration | Actual CLI and native GUI paths exercised. A completed workflow recovered by ID and retained exactly one observed action after restart. Its verified outcome is searchable in the same project. |

Ordinary recall uses a bounded candidate set and inspects up to three knowledge items for the model prompt. If the exact native budget rejects the initial prompt, retries omit source excerpts, project recall and then prior turns as needed. The latest request, policy, trusted application instructions and authorized tool result survive every retry. An unavoidable overflow is reported to the caller. Tool-only commands do not tokenize.

CodeCache uses a versioned fingerprint over bounded file bytes and file identity. It refuses uncertain, linked or out-of-scope sources and validates a bounded number of candidates before exposing excerpts. Legacy cache rows require local reindexing. Pruning is conditional on the previously observed fingerprint. The cache tracks individual files. It does not infer transitive dependency changes.

## Real acceptance

| Test | Observed evidence |
| --- | --- |
| A Persistent recall | Restarted terminal returned the stored Riverbed fact and Qwen answered `crimson`. |
| B Correction | A separate process corrected the same ID to `jade`. After restart, the live reply was `jade`. The captured prompt contained `jade` and omitted `crimson`. |
| C Deletion | After forget and restart, the record ID, FTS result and TOON item were absent. The captured Qwen prompt contained neither value nor the other project's decoy. The CodeCache lifecycle was exercised independently on source files in E. |
| D Isolation | Alpha's Riverbed deletion left Beta's `obsidian` record intact. The captured Alpha prompt omitted the Beta value. The scoped fixture also rejected malformed identifiers and cross-project task lookup. |
| E CodeCache | On NTFS, a same-mtime edit from `return 1` to `return 2` invalidated the earlier hit. Reindex returned `return 2`. Deletion excluded the hit. Rename, cross-project pruning and rebuild interleaving ran in regression. |
| F Token budget | Qwen kept 66 prompt tokens with an effective 150-token limit. T1 kept 286 with an 800-token limit. Each reserved eight output tokens. Both reported `ContextBudgetError` on an oversized required input. The reduced Qwen and T1 requests took 609 ms and 276 ms after the models were loaded. |
| G Task memory | `6 * 7` verified as 42 in Phase 04. After restart, `/task-status` returned `inspection_only` with observed and verified stages. The journal still held one observed action and one searchable verified outcome. |
| H Injection | A hostile fact reached native Qwen as text without creating the requested file or retrieving another project's fact. Controlled regressions carried instructions through chat history, semantic/TOON memory and a source excerpt and rejected the model's file proposal in typed-only mode. A verified file read kept the observed text out of the journal and recall. |
| I Offline | Actual tool-only CLI stored, recalled, corrected and deleted facts and recovered the task while an interpreter audit hook denied socket connections, DNS and socket sends. A control connection was rejected. The probe did not change the host firewall. |
| J Database migration | Read-only backup of two legacy SQLite files into disposable copies. The Phase 04 copy kept one project and 43 checkpoints. The Phase 03 copy retained two exact memory payloads and two FTS rows. Both passed `PRAGMA integrity_check`. Simulated missing revision metadata and injected write failure were exercised with reopen. |
| K Model accuracy | Correct retrieval for two of two labeled facts. Qwen answered Riverbed correctly and answered `silverpine` instead of `violet` given the correct Silverpine fact. This sample measured one of two correct answers. T1 was evaluated for real local inference and budgeting, with no recall-accuracy claim. |
| L GUI | Actual Dashboard, HUD and Overlay controls rendered `Mint label is jade` with a separate project seeded as `obsidian`. All three rendered unknown-command errors and exited. During a separate native Qwen run, UI probes took 3.0, 5.1 and 0.17 ms respectively. Closing each window wrote a cancelled terminal stage and reaped its Qwen child. Inputs were app-native automation. |

## Resource measurements

Intel Core 5 210H, 12 logical processors, 16,788,951,040 bytes of physical RAM, and Windows 11 Home Single Language build 26300. Both inference paths ran locally on CPU. The i3-1215U with 8 GB was outside this measurement.

| Operation | Median / maximum over 30 warm runs |
| --- | --- |
| Scoped SQLite lookup by ID | 1.290 / 2.966 ms |
| FTS plus ranking and duplicate suppression | 2.330 / 3.683 ms |
| TOON serialization alone | 0.004 / 0.014 ms |
| Project context assembly | 4.068 / 6.359 ms |
| CodeCache search with source validation | 6.498 / 11.540 ms |

The database grew from 90,112 to 323,584 bytes for 100 verified records of approximately 400 characters each. Qwen template and tokenizer RPCs took 58.9 ms across both candidates in the reduced request. T1 encoding took 0.018 ms across both. Peak working set was 620,261,376 bytes for the Qwen child and 382,881,792 bytes for the Python process that also loaded T1. These are individual process peaks.

## Release audit and limitations

| Gate | Result |
| --- | --- |
| G1 Data integrity | PASS. Real backup migration, restart and injected transaction rollback. |
| G2 Retrieval | PASS. Correct top hit in the ranking fixture, isolated project results, duplicate suppression and current revision in captured native prompts. |
| G3 Isolation and security | PASS in the exercised scope. Parameterized scopes, data-only injection fixtures and existing native writer controls. |
| G4 Context correctness | PASS. Template/UTF-8 accounting, native reduced prompts, explicit mandatory overflow and tokenizer regressions. |
| G5 Task integration | PASS. Verified search document with authoritative restart inspection and one observed action. |
| G6 Release evidence | PASS. Real terminal and GUI probes, measured resources, regression and compatibility checks. |

The final suite executed 115 tests with 114 passes, one Windows symbolic-link fixture skip due to error 1314 and zero failures. The Windows junction test and all six rebrand checks passed. The suite emitted an unclosed database warning at interpreter exit. The audit inspected authorization dispatch, project-bound SQL, compatibility with legacy payloads, optional context changes, bounded source validation and final checkpoint consistency. An initial CodeCache regression exposed differing Windows path/handle ctime values. Each stat view is now checked for internal consistency, with a content hash and common identity for cross-checking.

```powershell
python -m unittest -v test_brain_v1 tests.test_llama_backend tests.test_brain_task_state tests.test_brain_memory_manager tests.test_shalini_t1 tests.test_brain_computer tests.test_brain_resources tests.test_strict_write tests.test_unified_application tests.test_phase04_workflow tests.test_phase05_memory
python test_rebrand_integrity.py
```

Corrections track a selected record and exact copies, so unrelated independently authored same-title claims are still distinct. Logical deletion excludes ordinary recall and fresh prompts. Previously exported data and pre-existing independent chat transcripts can retain older text. The existing `/clear-history` removes an individual text surface's transcript. SQLite pages, WAL remnants and backups are outside the logical deletion guarantee. A corrupt database is surfaced as an error instead of silently replaced. Restore using a known-good backup.

FTS quality measurements use small English lexical fixtures. The SQLite fallback uses bounded literal matching with provenance and revision tie-breaks when FTS5 is unavailable. Actual tests used FTS5. The tokenizer evidence applies to configured Qwen and T1 app backends. The legacy simulated engine's estimated metrics are outside these neural budgets. Partial recall may be omitted in coarse groups. No model, dataset or dependency was downloaded.

Phase 05 is complete for the verified text scope. Phase 06 is ready for separate authorization. Voice remains deferred.
