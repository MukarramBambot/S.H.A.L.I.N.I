# Fault injection and reproducible regression

Final clean Phase00.6 Windows AMD64/CPython3.14.4 locked minimal Core venv, plugin autoload disabled: **223passed,0failed,1skipped,6deselected,45subtests passed in13.73seconds**. Included22 original lifecycle cases plus12 completion cases. Six separate rebrand integrity checks PASS; pip check reports no broken requirements. Exact command, testcase IDs and final log are retained in PHASE_02_COMPLETION_TEST_RESULTS.json.

| Fault / test | Actual result |
|---|---|
| blocked backend cancel while generation stalls | watchdog/other cancellation progresses; bounded join reports shutdown_incomplete and live owner; releasing fixtures reaps all lanes |
| twelve concurrent cancel calls | <=1 hook invocation, one terminal event; no request replay |
| token set immediately at final settlement | CANCELLED wins at settlement with one terminal; known response/effect evidence preserved |
| cancel after published completion | no token mutation/outcome replacement/duplicate terminal |
| repeated backend sequence | invalid_stream_order, no late token exposure or retry |
| cancel hook raises private exception | sanitized cancellation_failed diagnostic; hook lane reaped |
| second owned thread fails start | worker_startup_failed and earlier worker joined |
| two simultaneous SQLite claims | exactly one claim, one duplicate_request; no duplicate execution |
| DB writer lock | admission fails memory_database_failure within tested1s bound, no orphan row; fresh admission after release succeeds |
| exception before SQL commit | transaction rolls back; later claim succeeds exactly once |
| unknown tool result | FAILED +uncertain_effect, reconciliation_required, replay denied, called once |
| shutdown after completed work | no live owned lanes, admission closed, code=None |

Original suite additionally verifies queued stop, stream overflow/disconnect, native pending consent, native staged cancellation/rollback, approved write once, partial actual unified workflow, model/tool caps, project separation and lifetime retention overload.

Test-development failures were fixture defects: first combined run33passed/1failed/1teardown error (queued-before-start race and unclosed test SQLite connection); next33passed/1failed (FakeClock has value, not advance). Fixed only new fixtures with explicit started Event, contextlib.closing and existing clock interface. Focused rerun34passed; final broader run above clean. No production threshold or original test was weakened.

One skip: tests.test_strict_write.StrictWriteTests.test_symbolic_link_denied (Windows privilege1314). Six neural/training cases excluded as prior scope; five StageA cases uncollected. Optional/cloud/manual acceptance scripts not executed. No process-isolation implementation: subprocess startup/crash/IPC/termination-tree/Windows-spawn fault tests are N/A, not passes. SQL exception injection is rollback evidence, not a simulated machine power loss or filesystem-crash guarantee.


Completion checkpoint: 2026-11-19, base `a90442a46d5c249da9c8123910e46a519e5b146b`, branch `codex/v4-phase00-audit`. Original Phase02 reports/JSON remain historical evidence; this completion series supersedes their current implementation descriptions. No Phase03 work.
