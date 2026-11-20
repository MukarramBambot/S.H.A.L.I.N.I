# Phase03 fault injection and regression

Final full locked minimal Windows CPU profile: **401passed/0failed/1skipped/6deselected,45subtests passed in36.56s**. All346prior passing IDs retained;55new cases in tests/test_v4_backends.py. No budget plugin; tests.execution_plugin only supplies disposable DB/supervisor isolation. Exact argument vector, IDs, baseline comparison, logs and development corrections: PHASE_03_TEST_RESULTS.json.

| Area | Actual deterministic evidence |
|---|---|
| Versioned immutable contracts | Invalid protocol/task/messages/sampling/seed/bool/NaN/context, frozen dataclasses and exact tuple boundaries |
| Registry | Duplicate, unknown, unregistered, unauthorized external identity, SHALINI-only family selection; no implicit external fallback/import |
| Configuration | TOML known fields only; plugin/device/root injection rejected; traversal/absolute/Windows rooted-relative/ADS, invalid context/output/thread/time/queue/buffer limits |
| Admission | Matching request IDs cannot call manager or concrete T1 load/stream without exact scheduler admission; cancelled request constructs no adapter |
| Existing lifecycle bridge | Trusted IDs, increasing events, exactly one terminal, replay duplicate refused; output remains unverified text, not a tool grant/effect |
| T1 artifact boundary | Actual NTFS read/ancestor handles, missing/oversize/hardlink/junction denial; pinned manifest, oversized dimensions, invalid tokenizer and corrupted weights rejected before native loader |
| Streaming/buffering | True ordered chunks, one buffered result, unsupported native stream rejected pre-load; sequence/size/partial-crash/late-cancel faults cannot report success |
| Backpressure | Existing event_buffer_full fail-closed cancellation, bounded buffer with reserved terminal slot; no new buffering semantics |
| Cancellation/deadlines | Before dispatch, blocked initialization/generation, phase load/generation deadlines, blocked native cancel, cancelled late output, async CancelledError cleanup |
| Model resources | Missing/low-memory monitor fails closed, one active model route, queue saturation, no second loaded instance even on shared real governor/OS lease |
| Recovery | Init crash cleaned then fresh request works; no automatic retry; blocked/failed/slow cleanup retains lease/model, explicit reconciliation required; failed iterator close retained |
| Cleanup race | Synchronized generation fault blocks in cleanup; later cancel cannot begin native hook after cleanup atomically owns backend; caller still receives cancellation |
| Diagnostics | Bounded causal exception CLASS chain retained; private exception prompts/paths/tokens absent from public error/health/diagnostics |
| Previous phases | Whole authorization/contracts/lifecycle/replay/retention/closure/worker/legacy regression included: V4-007 containment and V4-015 protections preserved |

New unit fixtures deliberately use non-model bytes for invalid-artifact rejection; they never fake successful neural inference, train weights or require gitignored checkpoints. Actual valid trained-weight inference/tokenizer/output/cancellation/buffered/unload evidence is the separate existing-host probe in T1_ADAPTER_VERIFICATION. Real Phase02 Windows read-worker tree/owner-crash/named-pipe/socket faults also run in the full suite; no new T1 worker framework.

Development test corrections were retained/documented: an initially invalid output==context fixture failed collection; an initial new assertion used kind instead of existing event_type; backpressure initially expected waiting, corrected to the existing documented overflow-cancellation policy. Runtime thresholds/old assertions/skips were not weakened. Earlier full394/397/400passes reflect incremental additions; current401is authoritative.

One inherited symbolic-link fixture skips Windows privilege1314; native junction/hardlink checks did run. Six training cases deselected before setup; five StageA neural cases uncollected. No new skips hide faults. Real T1 positive probes completed; a cold-load repeat was refused under actual low RAM, then final-code genuine probe passed after natural headroom recovery with unchanged limits. Separate negative probe is not counted as a pytest failure/successful generation. No real Qwen/cloud/GUI/audio/LiveKit/i3 tests newly claimed. Optional T1 clean install remains unverified; host rebrand uses preinstalled Pillow, not minimal-vEnv image support.

GSD3-task structure,10changed/new Python AST parses, clean-venv pip check, six host rebrand checks and whitespace checks recorded in static/evidence artifacts. No linter/typechecker installed or falsely reported. State/roadmap history and seven user-owned artifacts preserved. No production model/routing/default/DB/replay rollout changes or Phase04 work.
