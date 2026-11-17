# SHALINI Brain V3.1 Phase 04 acceptance

**Phase 04 status: COMPLETE** on 2026-11-17. Baseline `3b64b86aaa6c50467fd9ff759719989009937f76`. Phase 04 continues the text-first Core. The existing model, memory and strict writer implementations remain authoritative. Voice acceptance remains deferred. Phase 05 is ready for separate authorization and has not started.

## Workflow and verification

An explicit `/task` text request supplies an ordered JSON plan. For example:

```text
/task {"steps":[{"operation":"write","arguments":{"path":"note.txt","content":"exact bytes"}},{"operation":"read","arguments":{"path":"note.txt","expected":"exact bytes"}},{"operation":"calculate","arguments":{"expression":"6 * 7","expected":"42"}}]}
```

The Core validates the full schema, operations, repetition rules, static file scope and budgets before action. Each step depends on verification of the preceding step. The defaults are four steps, three planned file calls, 45 seconds per step and the existing request deadline. Workflows use zero model calls and zero retries. Native write read-back is an extra verification read. The task clock applies to verification and the authorization checks. A blocked console or filesystem call may need to return before its terminal outcome can be recorded.

The workflow journal enforces `PLAN → READY → WAITING_AUTHORIZATION` for writes or `EXECUTING` for other steps. A granted write proceeds to `EXECUTING`. Observations precede verification. A failed or denied step stops the sequence and reports earlier evidence. Every step must verify before completion. The application contract distinguishes `COMPLETED_VERIFIED`, `COMPLETED_UNVERIFIED`, `BLOCKED`, `FAILED`, cancellation and deadline outcomes. Simple chat retains its prior path and no workflow executes when a model or memory record merely emits the syntax.

Writes use the Phase 02 gate and fresh trusted terminal consent. The gate still binds exact bytes, destination, existing state and expiry to a single-use approval. Preview details are shown only to the confirmer. Verification reopens the destination through the scoped native read and compares exact UTF-8 content. A read compares caller-specified expected content, and a calculation compares the deterministic result with the caller-specified answer. The journal records step identity, redacted observations, optional commit marker and verification method/digest. It stores neither file contents nor reusable approval data. Hashes identify bytes and are not proofs of their confidentiality.

## Recovery and security audit

- SQLite claims task IDs atomically and later updates require the same project and an open task. Duplicate submissions do not append to or restart the existing task. Retention is bounded per workflow by the maximum steps and transition count. Existing task history is kept.
- `/task-status TASK_ID` performs scoped inspection. It never resumes an operation. An interrupted write, uncertain commit or write without recorded verification requires reconciliation before a new request. A recorded commit remains visible if a later step, cancellation or final checkpoint fails. Corrupt journal data yields a blocked disposition. A process cannot distinguish an interrupted task from an in-progress task owned by another process, so check the original launcher before interpreting an in-progress journal from a second process.
- Registry access is limited to the existing scoped paths. File checks reuse Phase 02 validation and native NTFS handle protection. Calculation uses the existing bounded arithmetic parser. No arbitrary commands, model authorization, memory-driven dispatch, automatic fallback or automatic replay were added.
- The terminal reports the step and waiting consent. The GUI bridges expose a read-only progress snapshot for their own session during the existing request. Shutdown cancels the active request. Each launcher retains a single lazy Core per process. Text startup passes with optional voice imports blocked.

## Real acceptance

| Scenario | Evidence |
| --- | --- |
| Recovered approved terminal workflow | The interrupted run's disposable file contained exactly `verified Phase 04`. SQLite showed one protected execution, trusted approval, observed native commit, independent read-back, explicit read verification, calculation verification and `RESPOND/COMPLETED` with `VERIFIED`. No replay was needed. |
| Denial and interrupt | The recovered live Windows terminal accepted fresh QA input. A new denied write reported `approval_denied` and journaled `BLOCKED`. Ctrl+C at a separate pending approval journaled `CANCELLED`. Both files remained absent. The terminal printed its shutdown message. The outer PTY returned 1 after Ctrl+C. |
| Restart and budgets | A fresh terminal reopened the same SQLite database and reported completed, blocked and cancelled outcomes. The completed write still had one execution record. A five-step request exceeded the default budget before acting. |
| Dashboard, HUD and Overlay | Actual windows displayed durable step progress and verified completion in a delayed calculation fixture. Each rendered the malformed-plan error. Real native Qwen runs remained responsive with loading visible, and closing while inference was active recorded a single cancellation and stopped the child for each launcher. App-native automation exercised the windows with voice imports blocked. |
| Failure and security regressions | Fixtures cover invalid and injected plans, scope and budget rejection before dispatch, denial, fresh changed-operation consent, duplicate IDs, timeouts, corruption, partial completion and uncertain commit. Native NTFS tests verify exact write and read-back. Fault injection verifies that failure to journal a terminal outcome preserves committed evidence and requires inspection. |

One Dashboard test close produced a pywebview WebView2 disposed-object warning after the harness requested destruction. The separate close-during-inference probe exited cleanly with its child stopped. The GUI evidence is app-native automation. Terminal QA used the real console approval prompt with QA-entered input for disposable paths.

## Development-host performance

Windows 11, Intel Core 5 210H, 12 logical processors, 16,788,951,040 bytes RAM. No i3-1215U/8 GB target result was measured.

| Probe | Result |
| --- | --- |
| Two-step plan parse, 300 samples | 0.025 ms p50 / 0.062 ms p95 |
| Two verified calculation steps, 40 warm requests | 160.43 ms p50 / 198.98 ms p95 |
| SQLite checkpoint writes, 440 samples | 14.282 ms p50 / 20.429 ms p95 |
| Warm workflow sample process | 4.30 CPU-seconds total; 44.79 MiB peak working set |
| App-native progress handling during the delayed fixture | Dashboard 3.76 ms, HUD 2.71 ms, Overlay 0.15 ms in single control samples |
| Loading-control interaction during native Qwen | Dashboard 6.02 ms, HUD 6.79 ms, Overlay 0.12 ms in single control samples |
| Native Qwen cold / warm request | 1,836.71 / 261.16 ms, 597.39 MiB peak child working set, 367.4% peak sampled child CPU across 12 logical processors |
| Native Qwen cancellation / following request | 11.51 / 1,424.23 ms, both owned child exits verified |

The saved run logs reside in `%TEMP%` under `shalini-phase04-*.log`. The earlier targeted log ran 71 tests with 70 passes, no failures, one symbolic-link permissions skip, and exit code 0. The final suite ran **106 tests in 13.959 seconds**, with **105 passed, zero failed and one symbolic-link permissions skip**. All six rebrand checks and both JavaScript syntax checks passed. The final Qwen benchmark passed. No QA terminal, model server or LiveKit process remained.
