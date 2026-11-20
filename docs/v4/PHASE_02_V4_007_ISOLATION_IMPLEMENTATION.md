# Phase02 isolation implementation

2026-11-20, baseline bbf7bc5570352851df4ef808cb4190824d5db08e. Changes extend the actual317-pass implementation. New supervisor is a synchronous disposable operation adapter under existing coordinator admission, not a planner/scheduler/authority/replay service.

## Actual execution

Scoped Agent -> registry.dispatch(read_text_file) -> ReadWorkerSupervisor.read -> Windows spawn -> existing KillOnCloseJob -> READY/1 -> closed JSON read command -> bounded UTF-8 result -> cancellation check -> verified cleanup -> original lifecycle. A worker cannot receive a path until job assignment and READY validation. User/model IPC never chooses a function, module, executable or policy. Constructors/test doubles are trusted Python, not an IPC API.

At most2jobs, no worker queue, no replacement when a cleanup failure retains its slot. Parent input/output16KiB, path4096characters and encoded envelope16KiB, result2000characters. Startup min(5s,remaining total deadline); no retry/fallback/reset. Per-process256MiB/job384MiB/4process Windows limits include incidental venv-launcher descendants. Two simultaneous jobs have aggregate job memory ceilings768MiB; caller/coordinator/SQLite/process overhead is additional. CPU work is bounded by process counts/deadline, not CPU-rate throttling.

Each worker has an explicit request ID, stop Event, duplex Pipe, spawn Process, job and cleanup lock. Child has no model, grant, database connection, tool registry or shell command entry. Pipe is byte/JSON based; no recv/pickle of untrusted objects. Startup uses trusted multiprocessing spawn serialization only. spawn entry points are module-level and GUI/main guards retained. Existing launchers have guarded main entry; no import-time GUI opened by the worker. Windows-only strategy fails closed on unsupported systems/assignment failure.

Cancellation checks occur before construction/start/release, during response polling and after response. Cleanup signals stop, allows50ms graceful exit, snapshots actual job member handles, terminates disposable job, waits bounded aggregate500ms on those handles, joins parent500ms and checks job active membership up to500ms. Cleanup has a finite approximately1.55s wait budget plus OS call overhead, not a hard kernel-wall-time guarantee. A slow startup syscall stays owned by the already-bounded parent. Even when the parent exits first, the job is terminated and remaining members checked. Failed cleanup keeps job/process/channel/slot referenced, returns shutdown_incomplete and cannot publish successful data. Trusted retry of cleanup is safe; the read itself is never automatically retried.

shutdown marks closed, signals owned workers and waits at most its supplied observer interval; it does not run competing cleanup or assume a logical cancel killed a process. Application shutdown merges pending reader request IDs into the existing ShutdownReport. Normal request finally owns cleanup. Unsettled records remain until cleanup returns; no parallel cleanup/replacement pools.

On application crash, non-inherited kill-on-close job handles close and Windows terminates members. Actual owner-crash test verifies this, including the worker's descendant chain. Existing durable STARTED/uncertain request claims still require safe reconciliation and reject replay after restart. There is no second durable read ledger; reads carry no mutation effect to reconcile. Existing stateful/side-effecting work remains in original owners and native intent/commit/uncertain protocol; no effectful child is forcibly killed.

## Exact runtime source changes

| Path | Change |
|---|---|
| brain/worker_supervisor.py | New closed disposable read adapter, spawn/IPC/ownership/deadline/cleanup/shutdown |
| brain/inference/windows_job.py | Reuse original KillOnCloseJob; add optional limits, PID assignment, active membership, bounded member handles/waits and termination; old constructor flags/default unchanged |
| tools/registry.py | Scoped read_text_file dispatch uses supervised adapter; mutation guards unchanged; trusted unscoped ABI remains |
| brain/application.py | Merge reader shutdown ownership into existing report |
| brain/contracts/failure_policy.py | Classify worker/IPC/capacity/storage codes; no worker automatic retry/fallback |
| brain/ollama_client.py | Close actual HTTPError on every retry/error/cancel path |
| brain/router.py | Stop before alternatives; rethrow cancellation/contract failures, release selected key; sanitize provider details in errors/logs |
| memory/embed.py | Shared deadline/cancellation, bounded body/vector, no cancellation-to-keyword fallback |
| memory/store.py | Scoped bounded recent memory window and cancellation checks after locks/before late persistence; no schema/data migration |
| tools/browser.py | Scoped existing-page-only bounded remote read; retain trusted unscoped ABI |

Test support: tests/execution_plugin.py adds isolated supervisor per test and asserts settlement. New tests/test_v4_worker_supervision.py and trusted tests/worker_fault_entries.py exercise actual processes, named pipe, socket and fault paths. tests/phase02_isolation_benchmark.py measures real read workers plus unchanged earlier coordinator fixtures. No original test source, backend selection/defaults, grants, request_claims or identity_rollout implementation altered.

Primary/fallback policy: cooperative loops stay cooperative; native T1/Qwen interruption remains original; HTTP/stateful work keeps bounded owner. Disposable read has one attempt and no inline fallback. Existing ReadOnlyFallback is opt-in/max2 for get_time/get_system_info only, requiring original request/deadline and no mutation. No cancellation/permission denial/invalid input/uncertain mutation creates another attempt or approval. Router uses only its original configured legacy model policy and is fenced before each alternative; SHALINI-only continues to reject that legacy route.

Error mapping uses existing lower-case codes: cancelled, deadline_exceeded, worker_start_failed, worker_crashed, worker_unresponsive, ipc_failure, backend_unavailable, worker_capacity/resource_budget_exceeded, authorization_required, permission_denied, commit_outcome_unknown, shutdown_incomplete, claim_capacity, memory_database_failure/storage_busy/storage_corrupt. FailurePolicy provides safe public message, stable diagnostic code, retry eligibility, cleanup and severity; detailed worker/file/prompt/approval data are not put into public errors. Worker unavailable has no fallback permission. asyncio.CancelledError is not swallowed by Exception handlers; BaseException finally cleans owned resources then propagates, or reports incomplete cleanup.

Dependencies unchanged: standard-library multiprocessing/ctypes/json/threading and existing pinned pytest/psutil for tests/measurement. No new third-party source/license obligations, native language code, model/asset download, model replacement, training or GPU stack. Generic isolation frameworks and process-wrapping stateful model/DB/write calls were rejected because they do not prove rollback and would duplicate existing authority.

Rollback is a reviewed revert of this milestone commit, preserving user work and DBs. It removes this supervised-read route/limits while retaining the prior bbf7bc5 safety baseline; reverting the older authorization commits would reopen vulnerabilities and is not part of rollback. No production finite rollout, backup/adoption or database migration executed. STOP after02.
