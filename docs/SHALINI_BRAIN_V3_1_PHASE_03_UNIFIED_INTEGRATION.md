# SHALINI Brain V3.1 Phase 03 unified integration

Phase 02 baseline `9d2c7db505b87c446fca66d698ad0f9afecd7509`. It introduced the scoped NTFS writer. Phase 03 connects application inputs to the existing Core. The new route is opt-in.

## Verified entry points

| Input | Previous call path | Enabled path and output |
| --- | --- | --- |
| Terminal `main.py` | `input()` → legacy `Orchestrator.handle` or `Agent.run` | `input()` → shared text session → Core → existing terminal output. CLI exit words and shutdown remain at the interface. |
| Wake-word `voice_main.py` | WakeWord → WAV recording → STT → legacy `handle` → `say` | Same recognition and synthesis calls. Recognized text enters the voice session. In unified mode recognition failure produces a retry message without submitting a request. |
| LiveKit `shalini_live.py` and `voice/livekit_adapters.py` | STT → last user transcript → legacy executor → ChatChunk → TTS | Job creates the shared voice session. The existing stream uses `handle_async`, then sends the same type of ChatChunk for speech. Barge-in cancellation forwards to the active request. Job shutdown cancels that session; process shutdown owns the Core. |
| Dashboard and HUD | Webview `ShaliniAPI.ask` → lazy legacy handler | Existing API methods use the common text factory and return formatted Core results. |
| Overlay | Tk entry → existing worker thread → legacy handler → bubble | Worker uses the common text factory. Its response still reaches Tk through `root.after`. |

The desktop orb launches the separate LiveKit voice process. Its unused legacy accessor is outside the request path. Compatibility launchers that delegate to these modules inherit the routing. Fixed, directly user-invoked UI buttons are outside model tool dispatch. Voice WebRTC/audio, browser rendering, wake-word detection and legacy provider routing were not reimplemented. LiveKit shutdown hook signature was checked against the vendor's Python guidance. [LiveKit job cleanup](https://docs.livekit.io/agents/server/job/#post-processing-and-cleanup)

## Configuration and contracts

Set `BRAIN_CORE_ENABLED = True` in `config.py` to opt in. Default is **False**. The compatibility route keeps its original providers, fallbacks and tool behavior. Under unified mode, choose `BRAIN_CORE_BACKEND` as `tools`, `qwen` or `t1`. The opt-in default is `tools`. Qwen requires an explicit `SHALINI_GGUF_MODEL` and the existing llama-server configuration. T1 requires `BRAIN_CORE_T1_CHECKPOINT`. Unified mode records the backend selection and `fallback_used=False`. Backend failures and policy denials stay in Core with no legacy retry. One process reuses one lazy Core with one active request. Independent OS processes have independent Core instances, so running multiple full launchers can still load more than one model.

`BrainRequest` carries the interface source, untrusted user text, trusted request and session IDs, project root, language hint, optional backend preference, original request time, cancellation, tool budget and output limit. The adapter chooses the IDs. `BRAIN_CORE_PROJECT_ID` selects the trusted project independently of the session ID. The request ID becomes the Core task ID and durable checkpoint key. The existing `ask` API remains available. `CoreHost` checks backend preference and rejects concurrent requests as busy. It does not queue retries.

Core reuses existing planning, recall, CodeCache, resource budget, inference and task checkpoints. It limits conversation history to two abbreviated exchanges per session, up to 16 sessions, in memory. Text and voice referring to the same configured project use the same project-scoped, persistent SQLite/TOON recall. Separate sessions do not share conversation transcripts. Existing memory, deletion and correction APIs are unchanged. The known CodeCache stale-file issue is deferred to Phase 05.

Application results distinguish task status, backend and execution mode, and verification. Ordinary model output remains `NOT_PERFORMED`, even if the task completed. A syntactically invalid proposal or denied tool is a failure. Only a writer that passed native transactional read-back and commit reports `VERIFIED` for the operation. This does not assert that the surrounding task or generated advice was correct. A failed recording after a verified transaction is reported as incomplete with the committed write outcome. The existing reviewed coding replacement and test verification API remains separate and unchanged.

## Tool boundary and failures

Exact time and system-info requests use Core's existing read-only authorization path. Unified neural inference can propose one writer action through a standalone JSON object with keys `tool` and `arguments`. Only `write_text_file` is accepted. Phase 02's `STRICT_WRITE_TEXT_FILE` flag remains independent and defaults off. With the flag off or the scope or consent missing, unified mode rejects a writer proposal. With it on, the selected project root and any registered root must agree, and the existing Phase 02 registry gate performs argument validation, trusted consent, scope revalidation and transactional execution. The session passes a terminal confirmer, which refuses in the absence of an interactive terminal. The hosted interface never accepts approval data from the model or Webview arguments. The compatibility path still contains legacy tools outside this policy.

The Core task budget governs inference and the pre-commit gate. Async transcript handling moves synchronous work off the event loop. Cancellation signals the active Core request and prevents pending approvals from committing. A blocking terminal prompt may need to return before the occupied worker is released. After a native commit has begun, Phase 02's cutoff applies. Existing Qwen cancellation unloads the child and a fresh application process is required to load it again. Model startup is bounded by the backend, and a cancelled or expired request cannot proceed after startup. Missing backend, preference mismatch, busy, closed host, deadline and tool failures are structured. A shutdown call cancels active work and defers backend cleanup until that work has returned.

## Files

- Core and contract: `brain/core.py`, `brain/cognition/reasoning.py`, `brain/request.py`, `brain/application.py`, `config.py`.
- Entry points: `main.py`, `voice_main.py`, `shalini_live.py`, `voice/livekit_adapters.py`, `shalini_dashboard.py`, `shalini_hud.py`, `shalini_overlay.py`.
- Isolated coverage: `tests/test_unified_application.py`. Phase 03 plan, evidence and state are under `.planning`.

## Verification and readiness

The real CLI subprocess consumed stdin, displayed the deterministic answer and persisted a completed Core task. Tests invoked the actual wake-word loop, LiveKit entry point and chunk adapter with recognition, output and SDK transport fixtures. GUI ask handlers and the Tk worker were called directly; no real window rendering was measured. The host lacks LiveKit, sounddevice and pywebview. Live microphone, audio transport, synthesis playback and graphical window verification remain blocked. No dependencies, model files or third-party application were installed for this phase.

The final regression run executed 78 tests in 15.018 seconds: 77 passed, zero failed, and one skipped because the account could not create a Windows symbolic link. Native junction rejection passed. All six separate rebrand checks passed. The new 13-test suite checked the opt-out route, backend selection, SQLite reopen and durable task records, per-session history, same-project text and voice recall, cross-project exclusion, approval parity, wrong destinations, cancellation, and the difference between a completed response and a verified write. Approval tests supplied consent through a fixture and exercised actual local NTFS commits. The existing Phase 02 suite exercised native rollback. The suite emitted a SQLite connection ResourceWarning on process exit.

```powershell
python -m unittest -q test_brain_v1 tests.test_llama_backend tests.test_brain_task_state tests.test_brain_memory_manager tests.test_shalini_t1 tests.test_brain_computer tests.test_brain_resources tests.test_strict_write tests.test_unified_application
python test_rebrand_integrity.py
```

### Host measurements

Windows 11 Home Single Language build 26300, Intel Core 5 210H (8 cores, 12 logical processors), 16,788,951,040 bytes RAM (~15.64 GiB). Each backend ran in its own process with a disposable SQLite database and the existing local model files. Peak memory is Windows working set. These are measurements on this host. The i3/8 GB target remains unmeasured.

| Path | Wall time | Peak working set |
| --- | ---: | ---: |
| Tool-only cold text task | 31.57 ms | 44.07 MiB Python peak across the tool-only run |
| Direct Core, 100 warm tasks | 18.20 ms p50 / 42.24 ms p95 | Same process |
| Text adapter, 100 warm tasks | 19.16 ms p50 / 42.92 ms p95 | Same process |
| Async voice transcript, 100 warm tasks | 34.08 ms p50 / 45.04 ms p95 | Same process |
| Qwen 0.5B GGUF cold load and request, 3 tokens | 1,543.95 ms | 44.30 MiB Python + 596.61 MiB native child |
| T1 reference checkpoint cold load and request, 24 tokens | 10,137.55 ms | 407.72 MiB Python |
| T1 repeat with CPU timing, 1 token | 7,364.47 ms | 359.66 MiB Python |

The warm tasks used `6 * 7` and included SQLite task checkpoints. Median differences from direct Core were 0.96 ms for text and 15.88 ms for the async transcript path. These are differences between measured paths, including scheduling and journaling, rather than isolated adapter cost. The 1-second tool-only idle sample registered 0 ms CPU time at system timer resolution. A pre-cancelled request returned in 0.013 ms. Active Qwen cancellation returned the worker in 23.51 ms and unloaded the child. The Qwen child resource snapshot read 378.8% CPU on the host's 12 logical processors. The timed T1 repeat consumed 5.81 CPU-seconds in the Python process. Transcript latency begins after recognition and excludes transport and audio playback.

Both neural probes used the existing local backends without fallback, restored an indexed fixture into recalled context, generated tokens, and kept the voice-session arithmetic route available. Qwen answered the recall probe with the record type rather than the requested marker. T1 generated malformed or empty text across the two runs. Treat these as backend execution checks. Neither established answer correctness.

**Phase 03 status: INCOMPLETE.** Keep the feature opt-in. Live microphone, transport, audio playback and graphical window checks are still required before Phase 04 readiness can be signed off. Phase 04 has not started.
