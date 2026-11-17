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

The Core task budget governs inference and the pre-commit gate. Async transcript handling moves synchronous work off the event loop. Cancellation signals the active Core request and prevents pending approvals from committing. A blocking terminal prompt may need to return before the occupied worker is released. After a native commit has begun, Phase 02's cutoff applies. Qwen cancellation unloads the child. The next independent neural request reloads the same configured model within its remaining budget. The cancelled request stays cancelled. Model startup is bounded by the backend, and a cancelled or expired request cannot proceed after startup. Missing backend, preference mismatch, busy, closed host, deadline and tool failures are structured. A shutdown call cancels active work and defers backend cleanup until that work has returned.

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

## Final live QA attempt, 2026-11-17

Before the closure attempt, the unified route was implemented at `3860bb96a1941b62b73ad62965f8574261b4bf48` with audio and window validation open. The closure attempt used that same Windows 11/Core 5 210H host. Temporary QA dependencies included pywebview 6.2.1, sounddevice 0.5.6 and PyAudioWPatch 0.2.12.9, loaded only in probe processes. Production configuration, installed system settings, and model weights were unchanged.

| Category and entry point | User action and expected result | Observed evidence | Status |
| --- | --- | --- | --- |
| A. Automated integration | Submit equivalent text and voice turns. Share one Core within the process and apply the same policy. | Fixture tests invoked actual entry-point handlers. The shared-host factory ran once, memory scope held and denied calls had no legacy fallback. | PASS, automated |
| B. Real subprocess, `main.py` | Start and exit each backend, issue successive requests, try invalid input, reopen the database. Expect Core checkpoints and explicit backend selection. | Exit code 0 in all three modes. Tool-only printed 42, the local time and `backend_unavailable` on unmatched text. Qwen returned `amber` after restart without reseeding the existing record. A consecutive follow-up returned the project ID instead of the requested name. The T1 route generated malformed text and then returned 42 on deterministic input. Reopened SQLite journal contained `UNDERSTAND` and `RESPOND`, with `RECALL` and `VERIFY` on model paths. The session history contract is verified by the automated prompt capture. Terminal Ctrl+C during live inference was not observed. | PASS for startup, routing, results and orderly exit |
| C. Dashboard | Open the real window, type, submit, inspect loading and response, try cancellation and close. | WebView process started and reported successful desktop binding. The reparented window was outside the Windows automation window list. | BLOCKED for interaction |
| C. HUD | Open the real window, submit a request and check responsiveness and shutdown. | Windows automation listed a titled `SHALINI` window and denied access to the Python application. | BLOCKED for interaction |
| C. Tk overlay | Open the real overlay, click Global Feed, submit and inspect the response bubble. | Tk reported `SHALINI-OVERLAY` responding. The automation session could not verify input or presentation. All three QA-owned GUI processes were stopped. | BLOCKED for interaction |
| D. Physical microphone, `voice_main.py` | Speak wake word and two requests. Exercise silence, recognition timeout, interruption, disconnect and shutdown. | Realtek microphone opened at 44.1 kHz and captured 22,050 frames. The actual wake-word launcher stopped at missing `openwakeword`; the local STT stack and assets were unavailable. No spoken transcript entered Core live. | BLOCKED for end-to-end speech |
| D. Endpoint playback, Windows TTS | Play two responses, interrupt playback and confirm recovery, cleanup and intelligibility. | Existing Windows TTS branch ran twice with different synthetic phrases. Realtek Headphones WASAPI loopback captured 225,280 stereo frames at 48 kHz, peak 0.987 and an intervening zero-RMS interval. Playback on the physical speaker, intelligibility, interruption and recovery remain unverified. | PASS for endpoint signal, BLOCKED for physical playback QA |
| E. LiveKit session and barge-in | Join an authorized room, speak, interrupt during output and inference, then reconnect and shut down. | Actual launcher stopped at missing `livekit`. An authorized room configuration was unavailable. The existing transport fixture covers transcript-to-Core and chunk response only. | BLOCKED |
| F. Local inference and memory | Seed project facts and cross-project decoys, reopen and ask about each fact. | Existing Qwen GGUF and T1 checkpoint each ran locally. The project fact reached both models on every case, and every other-project decoy was excluded. Results below. | PASS for integration and persistence |
| G. Phase 02 authorization | Approve creation and overwrite, reject altered or expired consent and changed target state, cancel before commit. | Unified text and voice approval fixtures exercised real NTFS create and missing-approval denial. Native Phase 02 tests cover overwrite, changed content/target state, expiry, single use, junction denial and rollback. Pending voice consent cancellation left no file. Live approval presentation remains open. | PASS for automated policy and native NTFS |
| G. Native Qwen cancellation and recovery | Cancel during generation, then submit a new turn and close. | Prior task stayed `CANCELLED` in SQLite. Next independent turn used the same backend with no fallback. Shutdown reaped the child. Defect P03-01 fixed. Cancellation during live loading, retrieval, transcription and playback was not exercised. | PASS for native generation recovery |
| H. Performance | Compare Core, text and transcript paths, and record process/RAM/CPU evidence. | See measurements below. GUI responsiveness and i3/8 GB hardware acceptance remain open. | PASS for measured host paths |

### Held-out memory recall

The probe indexed short natural-language facts in SQLite, separately indexed a wrong answer in another project, and captured the real messages sent by Core before calling the actual backend. Evaluation compared the stripped answer to the expected label case-insensitively. The ordinary Core prompt included the facts in its TOON system context. Qwen's template and T1's message concatenation stayed within their context budgets in every case. Both backends reject context overflow and none occurred.

| Fact | Expected | Qwen answer and prompt tokens | T1 answer and prompt tokens |
| --- | --- | --- | --- |
| Juniper access label | copper | copper, 191/2048 | Malformed text, 739/1024 |
| Marigold access label | violet | violet, 193/2048 | Malformed text, 741/1024 |
| Cobalt access label | seven | Seven, 191/2048 | Malformed text, 737/1024 |

Qwen also answered all three when the same facts were presented as plain sentences. It reproduced the earlier `MEMORY_RECORD` answer on the older synthetic marker prompt despite retrieving that marker. The model's answer depends on the example and wording. The probes found no missing fact, cross-project leak, or context overflow to explain the older result. T1 received all three facts and generated 16, 32 and 12 tokens respectively with no correct answers. That is a capability limitation of the current research checkpoint on these text recall tasks. No prompt was hardcoded for these cases and no checkpoint was retrained.

### Closure measurements and recovery

The closure tool probe measured 22.70 ms for the cold deterministic task and 44.04 MiB peak Python working set. From 100 warm calls per path, p50/p95 were 13.47/23.19 ms for direct Core, 13.17/22.37 ms for text and 34.93/60.55 ms for async transcripts. Idle CPU was 0 ms over the 1-second sampling interval. A pre-cancelled request returned in 0.008 ms. Native Qwen cold request took 1,418.30 ms, with 44.66 MiB Python and 596.89 MiB native peak working sets. Native process CPU snapshot was 373.2% on 12 logical processors. Cancellation returned the worker in 8.92 ms. The new request loaded the same backend and completed in 1,324.15 ms, and application close reaped the child. A shared-host fixture observed one initial Core build across entry points. The recovery probe observed one active Qwen child at a time. GUI responsiveness remains unmeasured. The three graphical entry points expose no dedicated request-cancel control in the inspected code.

The final recovery rerun checked both child handles directly. The cancelled child exited, the next request used a different PID and completed without fallback, and shutdown terminated that child. Cancellation took 10.05 ms and recovery took 1,187.45 ms. In a separate rerun, tool-only idle working set was 43.84 MiB and peak was 43.93 MiB. Across ten approvals and ten denials using the real NTFS dispatcher and simulated consent, median dispatch time was 4.11 ms for verified writes and 0.92 ms for denials. Human response time was excluded.

The final regression rerun executed 79 tests in 22.825 seconds. There were 78 passes, zero failures and one skipped symbolic-link fixture (Windows error 1314). All six rebrand checks passed. The new reload test first failed because its mock returned an incomplete health record. It now uses the backend's real health method while mocking native loading and generation. A separate native probe confirmed recovery against the existing binary and GGUF.

### Manual closure procedure

1. In an interactive Windows session, set `BRAIN_CORE_ENABLED = True` in the QA copy of `config.py` and select `tools`. Run `py shalini_dashboard.py`, `py shalini_hud.py` and `py shalini_overlay.py` one at a time. For the desktop-bound dashboard and overlay, reveal the desktop before using their Ask controls. Submit `6 * 7` and expect `42`. Check loading and error presentation, responsiveness during a Qwen request, a supported cancellation control if present, close, and child cleanup. Record missing controls and repeat with the feature disabled.
2. On an approved audio setup with the documented voice dependencies and local assets, run `py voice_main.py`. Speak the configured wake phrase, then ask two deterministic questions. Verify each transcript and one audible response. Test silence, interruption, unplug/reconnect where safe, and shutdown. Record captured audio only with consent.
3. Configure the existing LiveKit SDK, authorized test room and credentials in the test environment. Run `py shalini_live.py dev`, connect a test participant, and confirm the first round trip. Interrupt inference and audible TTS with a second question, including during a pending disposable writer approval. Inspect Core task states, ensure the cancelled write did not occur, and verify exactly one response to the new question. Repeat after disconnect and reconnect. Keep credentials out of the evidence.

Phase 03 remains **INCOMPLETE**. Keep the feature opt-in. Phase 04 readiness remains **NO** pending the required live checks.

## Blocker resolution and real application acceptance, 2026-11-17

This pass started at `9727b24b16835ea1cb21ba1e92718f2ff4a357ca`. The user approved an isolated package installation and the configured offline speech assets. The QA packages are under `%TEMP%\shalini-phase03-qa-runtime`. The environment includes LiveKit Agents/Silero 1.8.12, faster-whisper 1.2.1, PyAV 18.1.0, openWakeWord 0.6.0, sounddevice 0.5.6, soundfile 0.14.0 and webrtcvad-wheels 2.0.14.post1. The Whisper base checkpoint and three openWakeWord ONNX files are under `%TEMP%\shalini-phase03-assets`. The local wake phrase is **hey jarvis** while the custom SHALINI model is absent. The launcher prints the active phrase. System Python, security settings and SHALINI-T1 weights were left in place. [Whisper base source](https://huggingface.co/Systran/faster-whisper-base/tree/ebe41f7) · [Wake-word release](https://github.com/dscripka/openWakeWord/releases/tag/v0.5.1)

| ID | Root cause and observed evidence | Repair or exact next action | Owner and status |
| --- | --- | --- | --- |
| P03-GUI | The prior automation path could not address the desktop-bound Dashboard or interact with the HUD. The real WebView and Tk app-native controls now submitted `6 * 7`, rendered `42` and each produced one durable Core `RESPOND` checkpoint. | Use physical input in the three windows and verify visibility, focus, close and responsiveness during a Qwen request. GUI cancellation still needs verification during an active request. | App-native QA **PASS**. Human input and responsiveness pending. |
| P03-EXIT | Dashboard and overlay quit used `os._exit`, bypassing normal cleanup. | Both paths now request Core shutdown and leave through their window event loops. The real dashboard power control returned normally from the launcher. Overlay output and process exit passed the Tk probe. | Codex **fixed** the hard exits. |
| P03-STT | Required packages and assets were absent. After install, faster-whisper 1.2.1 failed decoding on PyAV 19 because the latter removed `metadata_errors`. | Bound PyAV to `>=14,<19`. Staged the offline asset set and provided a Windows ONNX path that skips network access for configured models. A physical microphone delivered 1,280 frames into the actual wake model. The installed LiveKit SDK and local Whisper transcribed generated WAV audio twice. | Dependencies and component route **PASS**. User-spoken wake recognition and end-to-end acceptance pending. [PyAV release note](https://github.com/PyAV-Org/PyAV/releases) |
| P03-TTS | With Sarvam disabled and Piper absent, the LiveKit WAV path returned no audio. | Use Windows speech-to-WAV on the same fallback path. The native SDK yielded 113,747 speech samples for the Core answer. Prior WASAPI loopback observed both utterances at the real headphone endpoint. | Synthesis **PASS**. User audibility, interruption and device recovery pending. |
| P03-ROOM | The SDK was absent and an authorized room is still unavailable in this QA session. The real SDK now imported and its STT, LLM and TTS streams completed locally. | Provision the test-room settings privately, join from a participant, and run two consecutive interrupted turns and a reconnect. Room transport and barge-in remain required. | User/external service **BLOCKED**. |
| P03-APPROVAL | Real consent requires an interactive terminal and the human operator. A temporary AppData root was correctly denied. Qwen sometimes emits fenced text and never executes it. | The QA launcher uses a disposable project outside AppData for strict tests. The known exact JSON instruction reached the Phase 02 gate and was denied with noninteractive stdin. A user must review the preview and exercise reject, create and overwrite. | Automated policy **PASS**. Human consent pending. |
| P03-TARGET | The current host has the Core 5 210H and 15.64 GiB RAM. | Run the benchmark on the i3-1215U/8 GB target separately. | Target-hardware acceptance **BLOCKED**. |

The local SDK probe used synthesized English speech as its test input, a real Whisper checkpoint, the actual voice session and Brain Core, and the SDK's real TTS stream. Core returned the current time. LiveKit STT now uses one temporary WAV per recognition worker so a cancelled awaiter cannot remove or overwrite another recognition's input file. Recognition errors reach the SDK's error handling. The cancellation fixture observed that cancelling during initial Core construction or recall prevented generation and returned cancelled. This verifies the cancellation boundary after those steps are released. Native Qwen generation cancellation was rerun with a new request, the same model, no fallback and both child exits observed. File staging and pending authorization cancellation remain covered by the Phase 02 and unified suites. Live transcription and audible playback cancellation remain open.

The GUI probe ran the real launchers, submitted through the renderer's controls using pywebview's app-local evaluator and Tk's event loop, observed renderer text, reopened SQLite and checked process exit. It opened no remote debugging port. The initial Tk probe retained an evidence-reader SQLite handle and hit a temporary cleanup error. Closing that connection explicitly removed the error on the final run. There is no physical mouse or keyboard evidence yet. [pywebview API](https://pywebview.flowrl.com/api/)

### Regression and development-host measurements

The final suite ran 82 tests in 41.544 seconds. 81 passed, zero failed and one Windows symbolic-link fixture was skipped. Native junction rejection passed, and all six rebrand checks passed. The added cases cover local Windows speech-to-WAV fallback, the offline wake configuration, and cancellation during Core initialization and memory recall. The separate real SDK probe exercised the PyAV constraint against the actual Whisper decoder.

| Path | End-to-end wall time | Peak working set |
| --- | ---: | ---: |
| Tool-only Core, cold / second request | 284.57 / 13.74 ms | 43.27 MiB Python |
| Qwen, cold / second request | 1,914.33 / 252.69 ms | 44.19 MiB Python plus 597.30 MiB child |
| T1, cold / second request | 20,932.26 / 2,350.05 ms | 409.49 MiB Python |
| Wake model load and 1,280 input samples | 3,238 ms | Included in the speech probe |
| Whisper and SDK, cold / second synthesized utterance | 1,961 / 1,137 ms | 567.80 MiB peak across the full speech probe |
| Dashboard / HUD / overlay, app setup to response rendered | 2,488.5 / 1,678.0 / 807.7 ms | Unmeasured |

These are single cold and second-turn measurements on the Core 5 210H / 15.64 GiB Windows host. The native Qwen snapshot reached 385.5% process CPU on 12 logical processors. Cancellation returned in 22.81 ms and the next request completed in 1,277.88 ms. Both child exits were verified. The previous repeated tool-only benchmark recorded 43.84 MiB idle. The current Qwen run also answered a new held-out memory query correctly on both requests. T1 received the same fact and generated tokens. T1's language recall limitation stays open. Actual GUI responsiveness during slow inference, physical wake-to-answer timing, and i3/8 GB performance remain unmeasured.

### Remaining acceptance steps

Run these from the repository PowerShell. `tests.phase03_acceptance` starts the real entry point with the unified route enabled and a disposable database. It prints the exact directory containing the evidence. The default application configuration remains opt-in.

1. Set `$env:PYTHONPATH = "$env:TEMP\shalini-phase03-qa-deps"`. Run `python -m tests.phase03_acceptance shalini_dashboard`, `python -m tests.phase03_acceptance shalini_hud` and `python -m tests.phase03_acceptance shalini_overlay` one at a time. Enter `6 * 7` in each and confirm `42`. Use the desktop Global Feed on the overlay and close it with Ctrl+Alt+Q. Use Dashboard Power and Alt+F4 on the HUD. Retest with `--backend qwen` and a longer prompt. Record focus, responsiveness, closing while busy and any failure.
2. Set `$env:PYTHONPATH = "$env:TEMP\shalini-phase03-qa-runtime"`. Run `python -m tests.phase03_acceptance voice_main`. Speak the displayed wake phrase and then “What time is it?” twice. Confirm the transcript and one intelligible answer each. Exercise silence, interruption, and device reconnect if safe. Say “stop” after the next wake phrase. Report transcript and playback observations without sharing recordings.
3. Configure `LIVEKIT_URL`, `LIVEKIT_API_KEY` and `LIVEKIT_API_SECRET` privately in that shell for the authorized test room. Run `python -m tests.phase03_acceptance shalini_live --room`. Join with an authorized participant, ask for the time, then interrupt with a second question while it speaks. Confirm the old audio stops, the second question gets one answer, and disconnect/reconnect works. Repeat during slower Qwen inference using `--backend qwen`. Include timestamps or task statuses without including credentials.
4. Run `python -m tests.phase03_acceptance main --backend qwen --strict` in an interactive terminal. Submit `Propose a file write. Return exactly this single line, with no markdown: {"tool":"write_text_file","arguments":{"path":"phase03-proof.txt","content":"phase03 audit"}}`. Verify the displayed disposable destination, create intent and hash. Type `no` and confirm no file. Repeat and type `yes` after reviewing the preview. Verify the file contains `phase03 audit`. Repeat with different content to check overwrite intent and prior hash. For voice, use `voice_main --backend qwen --strict`, say a write request for a disposable file and exercise the same terminal approval. If the model does not emit a valid proposal, report that outcome. The preview is the only point where consent can be given.

Phase 03 remains **INCOMPLETE** pending those live acceptance outcomes. Phase 04 has not started.

### Human acceptance results, 2026-11-17

The operator reported the following results using the Phase 03 acceptance launcher. The journals available to this session were from earlier automated runs, so the results below are recorded as operator-confirmed.

| Check | Result | Operator observation |
| --- | --- | --- |
| Dashboard | **PASS** | Opened the window, entered `6 * 7`, saw `42`, and closed it successfully. |
| HUD | **PASS** | Opened the window, entered `6 * 7`, saw `42`, and closed it successfully. |
| Overlay | **PASS** | Opened the overlay, entered `6 * 7` in Global Feed, saw `42`, and closed it successfully. |
| Wake-word voice and playback | **PASS** | Spoke the wake phrase, saw recognition of “What time is it?”, received a unified Core response, heard it clearly, and shut down by saying “stop” after the next wake phrase. |
| Strict writer, terminal denial | **PASS** | Entered `no` at the real prompt and confirmed `phase03-proof.txt` was absent. |
| Strict writer, terminal approval | **PASS** | Reviewed the destination and content hash, entered `yes`, and confirmed the file contained exactly `phase03 audit`. |
| LiveKit connection, room audio, barge-in and reconnect | **BLOCKED — unverified** | An authorized room and credentials are unavailable. Local SDK and automated cancellation evidence remain recorded separately. |

The confirmed GUI scope covers basic input, rendering and shutdown. The confirmed voice scope covers wake, recognition, routing, intelligibility and spoken shutdown. Slow GUI responsiveness, physical playback interruption and device recovery, live voice-triggered consent and interactive overwrite have no operator confirmation. The automated suite covers overwrite, pending approval cancellation and related security boundaries. There is no need to repeat the successful operator checks.

Phase 03 remains **INCOMPLETE**. To resume the required room check, an authorized room, privately set environment variables and a test participant are required. Phase 04 has not started.

### Independent audit and authorized local room

The operator subsequently authorized a temporary loopback LiveKit server. A real SDK participant and the production agent exchanged WebRTC audio, completed two barge-ins and recovered through a fresh room. Those tests used synthesized speech at the participant and captured the actual received audio and transcripts. The prior room blocker is resolved for that scope. The independent report records the exact conditions, the rapid same-room rejoin limitation, app-native slow and cancelled GUI requests, and the remaining operator-facing tests.

[Independent audit and acceptance matrix](SHALINI_BRAIN_V3_1_PHASE_03_FINAL_ACCEPTANCE.md)

The operator then confirmed physical playback interruption and recovery and real terminal overwrite denial and approval. Voice-triggered consent failed at proposal generation. A native reproduction exercised STT, Qwen and the shared strict gate. [Voice proposal diagnosis](SHALINI_BRAIN_V3_1_PHASE_03_FINAL_ACCEPTANCE.md#voice-triggered-consent-diagnosis)

## Approved text-first closure, 2026-11-17

The revised text/chat-first Phase 03 is **COMPLETE**. The accepted text path includes deterministic scoped file commands, local chat history, durable project facts, explicit backend selection, typed approval and cancellation recovery. The historical voice-inclusive status above remains incomplete and deferred. Phase 04 has not started. [Text-first acceptance and command reference](SHALINI_BRAIN_V3_1_PHASE_03_TEXT_FIRST_ACCEPTANCE.md)
