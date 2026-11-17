# SHALINI Brain V3.1 text-first Phase 03 acceptance

2026-11-17 · **COMPLETE for the approved text/chat-first scope.** The original voice-inclusive scope remains incomplete and deferred. The spoken-write failure, room and device gaps, and prior passes are preserved in the [independent acceptance record](SHALINI_BRAIN_V3_1_PHASE_03_FINAL_ACCEPTANCE.md). Phase 04 is ready for separate authorization and has not started.

## Using the text path

Enable `BRAIN_CORE_ENABLED` for the unified path. The shipped default remains off. Select `tools`, `qwen` or `t1` explicitly. The four text launchers use the same request contract and a single lazy Core per process. They do not import optional voice packages or start LiveKit or the microphone on text startup. Dashboard unified startup displays offline weather until the user requests weather explicitly. The opt-out path retains its documented legacy behavior.

| Command | Effect |
| --- | --- |
| `/help` | Show local syntax. |
| `/write {"path":"note.txt","content":"exact text"}` | Request a create or overwrite preview with the exact typed bytes. |
| `/read {"path":"note.txt"}` | Read scoped UTF-8 text, with the native handle and 64 KiB limit. |
| `/remember {"title":"project label","content":"the label is amber"}` | Save a user-supplied project fact in the existing memory store and TOON recall index. |
| `/recall project label` | Search stored facts in the current project and show their IDs. |
| `/correct {"id":"MEMORY_ID","content":"corrected text"}` | Replace the selected project's stored fact. |
| `/forget MEMORY_ID` | Delete the fact and its search entry. |
| `/clear-history` | Clear recent model exchanges for this project and interface. |

Typed files use the independently enabled Phase 02 strict flag and configured disposable or trusted project root. The writer still checks the single-use approval against the destination, operation, bytes, and observed file state. With no trusted terminal confirmer it fails closed. A correction is a new command, task and preview. The GUI has no separate consent dialog. Deny an unwanted preview, then re-enter the full corrected command. The typed read shares scoped path validation and pins and validates native handles before reading. Reading does not add file content to the model prompt or history.

Text launchers never dispatch a model-generated write. Bare or fenced model tool output gets a typed-command message. Unsupported or malformed typed commands fail without fallback. Free-form Qwen requests can be imprecise and do not supply authoritative filenames or bytes. Voice behavior and the Phase 02 legacy strict writer are preserved. Text model output is labeled unverified. A successful native transaction is displayed as a verified write.

Recent text history persists locally in SQLite as at most two successful neural exchanges per project and interface, clipped to 100 characters on each side. Commands, tools and recognizable model tool proposals stay outside that history. The project fact store is independently scoped, can be corrected or deleted, and continues to supply TOON context. Use `/clear-history` to remove the saved exchanges on the current interface. This does not delete separately remembered facts. User-supplied facts are indexed as explicit assertions; their truth is not independently verified.

## Acceptance evidence

| Scope | Result |
| --- | --- |
| Terminal and Core | Real tool-only, Qwen and T1 CLI processes launched and normally exited with code 0. The terminal returned `42` in tool-only mode. Native Qwen returned `Hello!` and `Ready.` on real chat requests. The transcript shows the unverified label. |
| Dashboard, HUD and Overlay | Prior physical input and close acceptance remains valid. The real windows passed a 1.15 s fixture and active native Qwen runs with a voice-import guard. Each serviced its control path during generation, showed loading, journaled one response and released its child on shutdown. A separate real-window run displayed the `unknown_command` error in each and exited with code 0. |
| Qwen | Existing local GGUF produced text and handled a persisted Riverbed fact after restart with `CRIMSON`. A separate Silverpine probe returned the wrong value despite correct TOON context. Natural-language writes returned unsuitable text in the probe and created no files. Deterministic typed writes are the supported action route. |
| T1 | Existing checkpoint generated tokens through its own backend in the real CLI. Structured resource budgets and explicit selection remain in place. Output quality is still research-grade. No general conversational or coding capability is asserted. |
| SQLite, TOON and CodeCache | Actual terminal save, restart and cross-project miss passed. A captured native restart prompt included the prior two exchanges and correct TOON fact context. Regression coverage verifies retention, per-interface scope, correction, deletion and existing CodeCache behavior. |
| Files and consent | QA entered the responses at the actual Windows terminal prompt. Denial left no file, a corrected request displayed a new task/hash, approval created the exact bytes, a new overwrite preview included the prior hash, and approval plus read-back yielded exactly `final revision`. Malformed JSON and path traversal were rejected. Prior human terminal approvals and native security regression coverage remain valid. |
| Cancel and recover | Actual terminal Ctrl+C during Qwen output generation printed `CANCELLED`, journaled one `STOP/CANCELLED`, and accepted another successful Qwen request. The terminal printed its orderly shutdown message. The outer PTY reported code 1 on this interrupt run. Ordinary CLI exits returned 0. Native benchmark independently checked cancellation, reload and both child exits. |
| Regression | 92 cases ran, 91 passed, zero failed and one symbolic-link fixture was skipped for Windows permissions. Native junction rejection, all six rebrand checks and Dashboard JavaScript syntax passed. Existing voice tests remain in the suite. |

## Resource measurements

Host Windows 11, Intel Core 5 210H with 12 logical processors and 15.64 GiB RAM. No i3-1215U/8 GB result was measured.

| Measurement | Result |
| --- | --- |
| Cold tool-only terminal start, response and exit | 696.96 ms wall time |
| Warm text adapter, 80 deterministic requests | 20.09 ms p50 / 28.45 ms p95; 43.61 MiB post-run idle working set and 43.64 MiB peak |
| Qwen cold / warm request | 2,284.01 / 244.52 ms; 44.17 MiB Python peak and 597.39 MiB native peak. Child CPU snapshot 377.8% on 12 logical processors. |
| T1 cold / warm request | 7,303.66 / 380.54 ms; 424.01 MiB peak |
| Qwen cancellation / next request | 13.22 / 1,395.70 ms; both owned child exits observed |
| Native GUI control operation during Qwen | Dashboard 3.79 ms, HUD 6.21 ms, Overlay 0.10 ms in single app-native samples |

Cold model timings include the first request and loading. The GUI timing measures servicing a control while the backend is busy. Browser or weather actions initiated explicitly can still use the network. These checks establish local chat operation, without an OS-level egress restriction test.

## Deferred voice

Microphone, wake-word, STT, TTS, speaker behavior, LiveKit sessions and barge-in, and spoken file operations move to a separate milestone. The prior human results remain evidence for their original runs. The live spoken-write failure remains failed. Previously downloaded assets, voice launchers and tests remain in place. No voice service starts automatically in the accepted text path.
