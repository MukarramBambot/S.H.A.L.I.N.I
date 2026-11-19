# Worker isolation decision

## Decision

Retain bounded in-process request workers and add exactly one interrupt-hook lane. Do not create a generic disposable subprocess adapter for stateful legacy Agent, CoreHost, permission callbacks, SQLite services or file/shell operations. These share model/session/connection state or may persist effects; killing a process would not establish rollback. Python arbitrary thread termination is prohibited.

The only clearly pure candidates inspected are bounded envelope/plan validation and small deterministic calculations. A process for these would add spawn/import/IPC overhead without solving the blocked provider/input/write problem. Existing native Qwen server ownership is preserved, not copied into another manager. A fixed-code fresh-interpreter benchmark is measurement-only, uses subprocess.run timeout/check/reap, and is not a runtime executor or a sandbox.

## Owned lanes and failure containment

Default active2 -> two request workers, one watchdog and one interrupt worker, four total. Admission/payload/event/history/claim limits remain. Interrupt queue has at most one entry per retained request (default128); repeated/concurrent cancellation sets the same Event and never creates helper threads. The lane can block on an unsafe delegate cancel hook, but watchdog deadline checks and other requests continue. Queued interrupts can consequently be delayed; token propagation still occurs immediately. No replacement lane is spawned. Shutdown reports outstanding request/hook IDs and live thread names with shutdown_incomplete; borrowed service owners remain responsible for close after settlement.

Constructor failure closes admission/notifies lanes and joins all previously started threads before raising worker_startup_failed. A failed callback records cancellation_failed without private exception content. An occupied lane is not falsely reported reaped. No runtime IPC exists, so worker process crash/IPC failure/Windows multiprocessing-spawn/descendant termination tests are **not applicable, not passed**. Actual thread startup failure, blocked-hook timeout reporting and cleanup are tested. Future process work must pass the gate below before production use.

## Future Class C isolation gate

A fixed operation allowlist, bounded immutable JSON/dataclass request/reply decoding, spawn-safe top-level targets, __main__ guard, one supervisor owner, capped child count/IPC bytes, startup/execution deadlines and explicit WORKER_CRASHED/IPC_FAILURE errors are required. Cooperative signal then terminate/kill/reap is permitted only for a proven side-effect-free child with no tool/approval/DB capability and no child spawning. Cancellation, startup/crash/broken-channel/timeout/reap and Windows-spawn tests must run. Never serialize approvals, callbacks or arbitrary Python code. Do not introduce this infrastructure solely to run synthetic faults.


Completion checkpoint: 2026-11-19, base `a90442a46d5c249da9c8123910e46a519e5b146b`, branch `codex/v4-phase00-audit`. Original Phase02 reports/JSON remain historical evidence; this completion series supersedes their current implementation descriptions. No Phase03 work.
