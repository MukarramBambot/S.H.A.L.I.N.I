# Phase02 isolation fault injection — 2026-11-20

Final full ordinary locked minimal Core profile: **346passed,0failed,1skipped,6deselected,45subtests passed in22.91s**. Explicit tests.execution_plugin supplies disposable DB/supervisor isolation only. tests.v4_budget_plugin was NOT loaded. Existing317pass cases (including original286) remain in the final JUnit ID set;29new worker/call-site cases. No original test source was edited. Exact argument vector, case IDs, logs, comparison and earlier failures: PHASE_02_ISOLATION_RESULTS.json.

| Fault / actual entry | Verification |
|---|---|
| Scoped registry read | Real Windows spawn/file read/Unicode/2000char result; mocked inline callable must not execute; worker tree absent afterward |
| Worker startup failure / assignment denial | start/assignment fault before operation release; worker reaped, no slot leak/no inline fallback |
| Startup handshake stall / malformed ready | Real spawned child stalls or sends wrong protocol; deadline/IPC failure and reap |
| Worker crash | Actual os._exit(23); stable worker_crashed, handles/slot released |
| Worker timeout / blocked pure callback | Real stalled process, overall deadline; terminate/reap, no replacement |
| Oversized/malformed IPC | Actual32768byte frame or non-JSON result;16KiB receive limit and sanitized ipc_failure; process reaped |
| Cancellation before start, while blocked, repeated, after response | No process admitted before cancelled request; late response discarded; repeated cancellation idempotent; all real children reaped |
| Actual file-I/O block | Windows named-pipe server holds read open; cancel terminates/reaps worker without waiting for bytes |
| Actual network-I/O block | Local HTTP server holds provider response; original legacy owner remains active/unsettled; repeated calls busy; release causes cancelled outcome, not late result/tool |
| Saturation | Two real blocked jobs;12further attempts rejected worker_capacity; exactly two owned jobs until cancellation |
| Shutdown race | Signals stop, reports active request ID at zero observer timeout; no competing cleanup; new work rejected; eventually settled only after actual cleanup |
| Cleanup failure | Injected job termination error returns shutdown_incomplete and retains owner/capacity; restore native cleanup and explicitly reconcile; no fabricated successful result |
| Descendant cleanup | Real subprocess child (and possible Windows interpreter launcher) survives worker-parent exit; job termination, process-handle waits, membership check and PID absence verified |
| Supervisor owner crash/restart boundary | Actual owner os._exit(31); noninherited job handles close; real worker/descendant PIDs disappear. No parent-kills-children assumption |
| Resource limits | Actual QueryInformationJobObject verifies kill-on-close, active4,256MiB/process,384MiB/job |
| Input/grant/schema security | New closed worker schema rejects operation/context/invalid path injection; existing actual terminal handoff, expired/single-use approval, wrong-target/project, denied/uncertain writes all rerun |
| Embedding/capture | Body/read length/deadline constrained; cancellation propagates rather than keyword fallback; cancelled turn never persisted |
| Browser read | Scoped read never launches browser; bounded browser-side text slice; old unscoped mocked-ABI test remains passing |
| Router/retry | Cancellation never advances provider fallback, no private error log; Ollama HTTPError closed on cancelled retry |
| Replay/fallback | Full existing replay/closure suites rerun: identities, expiration, fingerprint/scope, downgrade, tombstones, atomic reconciliation, capacity/storage/restart and opt-in read-only fallback success/failure/denial |

Development failures were fixed rather than skipped: first341pass/1browser-ABI failure; second341pass/1immediate-descendant-PID observation failure; third342pass/1overly strict two-process assumption (venv launcher adds interpreter descendant). Cleanup implementation now waits native process handles; PID observation has bounded settling wait, and tree test asserts2..4real members then absence. Prior343pass run preceded final3coverage additions. No failed assertion was hidden by deselection/skip. Existing old low-RAM failure from the previous milestone remains historical; current full ordinary profile passed without budget simulation.

One original Windows symlink fixture still skips for privilege1314. Six training cases excluded before setup; five StageA neural cases uncollected. Existing native Qwen kill/reap tests are doubles; the new read supervisor/process tree/named pipe/socket cases use real Windows resources. No real model generation, external service, physical GUI/audio/LiveKit/i3 or optional deployment was run. Minimal venv rebrand image check lacks Pillow; five checks ran there and all six passed separately using the already-installed host Python/Pillow. No package installed to hide that optional-profile constraint.

AST parse14changed/new Python files, locked-env pip check, GSD3-task structure and git diff whitespace pass. Native ownership faults are supervised only for proven read-only work; stateful providers/SQLite/consent/writes remain bounded retained owners. Tests do not claim hard kernel-call preemption, hostile-Python sandboxing or permission to replay uncertain effects.
