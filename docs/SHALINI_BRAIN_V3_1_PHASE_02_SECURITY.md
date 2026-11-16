# SHALINI Brain V3.1 Phase 02 security

Phase 02 covers one model-facing tool, `write_text_file`, in the legacy Agent path. The reference study was committed at `989fd4e42c69d5fbe59c632b424f7f235cc42d1a` and inspected OpenJarvis `b3b7f07efda4ea30fe61f25309d4af5b9dba5c34`. This implementation uses standard Python and Windows APIs. It adds no OpenJarvis dependency or copied code.

## Enable the pilot

In `config.py`, set `STRICT_WRITE_TEXT_FILE = True` and `STRICT_WRITE_PROJECT_ROOT` to an explicit absolute project directory on a local fixed NTFS drive. Use a canonical path through existing ordinary directories. Example `STRICT_WRITE_PROJECT_ROOT = r"D:\\Projects\\DisposableProject"`. The root comes from trusted application settings. The model supplies only `path` and `content`. Root and flag changes during an approved operation cause rejection.

The flag defaults to **False**. That keeps historical compatibility behavior, including its unscoped model file writes. It is unsafe to treat flag-off behavior as a security boundary. Enabling the pilot covers `Agent.run` and legacy entry points that use that method. Direct registry dispatch remains available to trusted code for compatibility. Other tools, including directory creation, file reads, deletion, browser actions and shell execution, are outside Phase 02.

## Authorization and dispatch

Before the pilot, `Agent.run` decoded model arguments and sent the writer to the generic registry. The compatibility handler created parent directories and opened the destination in overwrite mode. It had no scoped authorization.

With strict mode enabled, Agent snapshots trusted settings and a unique task identity at the start of the run. It sends the original writer arguments to the strict registry entry and receives a structured result. The gate rejects malformed, non-object and duplicate-key JSON, missing or extra fields, invalid types or UTF-8, and payloads above 64 KiB. A caller can supply a trusted `threading.Event` to `Agent.run(..., cancelled=event)`. The model cannot supply or clear that event.

The preview uses the existing `safety.confirm` callback. It identifies the trusted task and root, destination, create or overwrite, payload size and SHA-256, and existing content hash for overwrite. The terminal prompt displays operation metadata only. The issued authorization remains in Python state and binds the exact normalized path, immutable bytes, task context and filesystem snapshot. The token has a 60-second preview lifetime and a synchronized single-use check. Missing, denied, expired, reused or mismatched approval never reaches the writer. EOF at the interactive prompt fails closed. The operator must control the trusted confirmation input.

Results distinguish `verified`, `rejected`, `cancelled` and an `unknown` commit outcome. Success means the exact staged bytes were read back and the native commit succeeded. An interruption around the commit call can prevent SHALINI from observing whether the OS committed. Treat an unknown outcome as requiring inspection before resubmission.

The `shalini.security` logger receives only tool, trusted task ID, operation, validation, authorization, execution, error category and timestamp. A bounded, process-local history of 256 events is available via `audit_history()`, including when informational logging is disabled. Neither the security history nor logger receives file content, paths, approval objects or credentials. The existing model conversation can still contain the model's own proposed arguments.

## Filesystem and cancellation boundary

Strict path rules accept conservative ASCII Windows name components, including ordinary internal spaces. Unicode text content is supported. Paths with absolute or drive-relative syntax, traversal, UNC paths, ADS syntax, device names, ambiguous separators or trailing dots/spaces are rejected. Leading-dot names, common configuration/credential names and database or credential file extensions are rejected. Known system and application-data roots are denied. Trusted environment values only add denied roots. They never expand allowed scope. This is a name-based sensitive-file policy. A personally sensitive file with an ordinary name should be kept outside the authorized root.

The adapter requires a local fixed NTFS volume with transactional filesystem support. It pins each ancestor using opened directory handles without delete sharing and opens reparse points for inspection rather than following them as approved objects. It fixes the volume identity through a volume GUID and checks canonical names obtained from handles. The snapshot binds ancestor identity and existing destination identity, modification/change timestamps, attributes and bytes. Existing hardlinked or oversized destinations are refused. Parent folders must already exist. Both create and overwrite use one NTFS transaction. Create uses exclusive `CREATE_NEW`, while overwrite must match the original target snapshot on the transacted handle. Data is written, truncated and read back within that transaction. The adapter rolls back on rejection or native failure. It never retries on the legacy handler and creates no application-managed temporary file.

The gate checks cancellation and expiry before consent, before staging and immediately before calling `CommitTransaction`. The final check is the cancellation cutoff. A cancellation arriving after that decision cannot reliably stop the kernel commit. The native transaction is limited to at most five seconds and the write runs synchronously. There is no post-timeout background writer. A terminal confirmation wait is independent of I/O time, and a late answer is refused. The transaction timeout is not a claim that every synchronous kernel or filesystem-filter call returns within five seconds.

TxF is deprecated and may be unavailable on future Windows versions, unsupported filesystems or systems with incompatible filters or policies. Those cases are denied. This pilot was exercised on local NTFS on this Windows host. It does not certify every Windows filesystem, third-party driver or privileged system reconfiguration. [Microsoft TxF isolation](https://learn.microsoft.com/en-us/windows/win32/fileio/txf-basic-concepts) · [CreateFileTransactedW requirements and deprecation](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createfiletransactedw)

## Verification

The tests use disposable directories. The actual legacy Agent entry point was exercised with a fixed model response and the real registry dispatch, validation and NTFS writes. The approval callback was controlled by the fixture. Coverage includes flag-off legacy behavior, approved create and overwrite, missing/denied/expired/reused authorization, changed root and contents, malformed input, Windows device and ADS forms, actual junction and hard-link rejection, cancellation after staging, native timeout, rollback and concurrent approval consumption. A competing thread attempted destination write/replacement and directory rename while the transaction was staged. Windows denied each operation.

The actual symbolic-link creation test is **unverified**. This account cannot create that fixture, and Windows returned error 1314. The native junction test passed through the same reparse-point check. No Windows permission or Developer Mode setting was changed.

The combined suite ran **65 tests with 64 passed, zero failures and one skipped**. All six rebrand checks passed. The suite exercised real trained T1 weights. A separate live Qwen smoke test initially hit the existing low-memory guard while TensorFlow tests were running. A sequential rerun completed with `GGUF_NEURAL`, generated four tokens and returned `ORCHID` from disposable SQLite memory. A tool-only reopen found the same verified memory. The test suite emitted the previously observed unclosed-SQLite connection warning.

```powershell
python -m unittest -q test_brain_v1 tests.test_llama_backend tests.test_brain_task_state tests.test_brain_memory_manager tests.test_shalini_t1 tests.test_brain_computer tests.test_brain_resources tests.test_strict_write
if (Test-Path -LiteralPath '_test_migration_sandbox') { throw 'Existing sandbox' }
python test_rebrand_integrity.py
```

## Performance

Measured on Windows 11 Home build 26300, Intel Core 5 210H, 12 logical processors and 16 GB RAM. The benchmark used local NTFS and warmed 1 KiB overwrites. Dispatch used a synchronous synthetic approval callback. Human wait is outside the measurement.

| Operation | Samples | p50 | p95 |
| --- | ---: | ---: | ---: |
| JSON, path and payload validation | 2,000 | 0.142 ms | 0.253 ms |
| Single-use authorization check | 2,000 | 0.0005 ms | 0.0005 ms |
| Legacy writer dispatch | 200 | 0.182 ms | 0.541 ms |
| Strict dispatch with immediate approval | 200 | 6.815 ms | 9.754 ms |
| Native transaction portion | 200 | 4.382 ms | 6.621 ms |

The 200 strict writes took 1.412 s wall time and 0.594 s process CPU time. The 200 legacy writes took 0.049 s wall time and 0.016 s process CPU time. Warm process RSS increased by 2.15 MiB across the full benchmark, including the adapter import, retained audit history and harness allocations. The sub-millisecond approval timings are approximate. Neither i3-1215U/8 GB performance nor per-component RSS was measured. The implementation adds no service or background tool worker.

<details>
<summary>Benchmark reproduction</summary>

```powershell
@'
import json, os, statistics, time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch
import psutil
from tools.registry import dispatch, dispatch_strict_write

process = psutil.Process()
before = process.memory_info()
from tools.strict_write import WriteContext, WritePreview, prepare_request, authorize, _writer

def stats(samples):
    values = sorted(samples)
    return {"p50_ms": statistics.median(values), "p95_ms": values[int(len(values) * 0.95) - 1]}

def measure(count, operation):
    samples = []
    cpu = process.cpu_times()
    start = time.perf_counter_ns()
    for _ in range(count):
        t = time.perf_counter_ns()
        operation()
        samples.append((time.perf_counter_ns() - t) / 1e6)
    elapsed = (time.perf_counter_ns() - start) / 1e9
    end = process.cpu_times()
    return {**stats(samples), "samples": count, "wall_s": elapsed,
            "cpu_s": end.user + end.system - cpu.user - cpu.system}

with TemporaryDirectory(dir=Path.cwd()) as directory:
    root = Path(directory)
    context = WriteContext(str(root), "benchmark", "benchmark", Event())
    args = {"path": "strict.txt", "content": "x" * 1024}
    wire = json.dumps(args)
    request = prepare_request(wire, context)
    legacy_args = {**args, "path": str(root / "legacy.txt")}
    (root / "strict.txt").write_bytes(b"old")
    dispatch("write_text_file", legacy_args)
    writer = _writer()
    report = {"validation": measure(2000, lambda: prepare_request(wire, context)),
              "legacy_write": measure(200, lambda: dispatch("write_text_file", legacy_args))}
    preview = WritePreview(context, request, writer.snapshot(request.target), time.monotonic() + 60)
    tokens = [authorize(preview, lambda *_: True) for _ in range(2000)]
    report["authorization_check"] = measure(2000, lambda: tokens.pop().consume(context, request))
    transaction_samples = []
    original = writer.write_exact

    def timed_transaction(*arguments):
        start = time.perf_counter_ns()
        result = original(*arguments)
        transaction_samples.append((time.perf_counter_ns() - start) / 1e6)
        return result

    def strict_operation():
        assert dispatch_strict_write(wire, context, lambda *_: True)["status"] == "verified"

    strict_operation()
    del tokens
    with patch.object(writer, "write_exact", new=timed_transaction):
        report["strict_dispatch_excluding_user_wait"] = measure(200, strict_operation)
    report["native_transaction"] = stats(transaction_samples)
    after = process.memory_info()
    report["memory"] = {"before_rss_mib": before.rss / 2**20, "after_rss_mib": after.rss / 2**20,
                        "rss_delta_mib": (after.rss - before.rss) / 2**20,
                        "peak_delta_mib": (after.peak_wset - before.peak_wset) / 2**20,
                        "process_threads": process.num_threads()}
    print(json.dumps(report, indent=2))
'@ | python -
```

</details>

## Scope after Phase 02

Production changes are limited to `config.py`, `brain/agent.py`, `tools/registry.py`, `tools/strict_write.py` and `tools/windows_write.py`. The test file is `tests/test_strict_write.py`. The documentation and GSD side-phase records describe the checked boundary. The file registry, Qwen, T1, and SQLite/TOON architecture require no migration. The pilot may be enabled only for an explicitly selected project. Broader action policy and default rollout are separate decisions.
