# V4-007 actual execution paths

Verified29fc6020d1d53aa4f6e8483484d366047502e588, codex/v4-phase00-audit, 2026-11-19. Seven user-owned files excluded. Prior00.5/01/02 authorizer/contracts, closure/replay/fault reports and GSD reviewed. The original risk was real: bare Agent/Orchestrator execution bypassed the coordinator; Agent had no between-call stop checks; orchestration and memory capture could create work outside request ownership.

```mermaid
flowchart TD
  UI[Terminal / Dashboard / HUD / Overlay Ask] --> F[application_session: original backend flags]
  F --> L[Legacy factory and Agent.run / Orchestrator.handle]
  L --> E[bounded_call: handoff capacity18, deadline, token]
  E --> C[Existing RequestCoordinator + SQLite claims]
  C --> S[execution_scope: shared ID / deadline / token / tool lock]
  S --> P[Original model router and provider]
  P --> V[Stop check before response or next operation]
  V --> T[Serialized tool boundary]
  T --> A[Existing registry / native strict authorization]
  A --> R[Intent / commit / uncertainty journal]
  S --> M[Request-owned memory capture]
  F --> H[Optional unified CoreHost: existing slot and native lease]
  H --> N[Same cancellation/deadline scope around native submit]
```

| Actual source / entry | Ownership and capability | Remediation / evidence |
|---|---|---|
| main.main/_chat_loop -> application_session -> Agent.run or Orchestrator.handle | CLI input stays caller-owned; Ctrl+C cancels owner then closes runtime | real terminal factory unchanged; actual CLI subprocess regression; native prompt handoff test |
| shalini_dashboard.ShaliniAPI.ask/_orchestrator and main closing event | one nonblocking Ask slot before initialization; original factory type/model | duplicate callback rejected; closing calls close_application; actual headless Ask execution tested |
| shalini_hud.ShaliniAPI.ask/_orchestrator; existing closing callback | same one-Ask handoff and shared application boundary | actual blocked factory test proves registered ownership and rejects late initialization |
| shalini_overlay.Overlay._submit/_ask_worker/act_quit | existing one pending worker; late callback suppressed after close | actual Ask method and closed-widget callback tests; quit cancels before destroying root |
| legacy_runtime.build_legacy/bounded_call/LegacyBoundary.invoke/_Dispatch.stream | factory and turn both go through EXISTING coordinator, no second scheduler | bootstrap slots18, pending16, active<=2, core model/tool leases1 mean default one executing legacy call;4fixed coordinator threads; at most32live session owners |
| Agent.run -> router.chat / providers._post / ollama_client.chat | shared request token and total120s deadline at real calls | HTTP timeout min(configured,remaining); post-response and per-attempt checks, cancellation-aware retry wait; response body<=1MiB/error body<=64KiB; native abort not invented |
| providers._ollama _LOCAL_LOCK -> ollama_client.chat | old local lock/provider selection preserved; request owner remains occupied if foreign call stalls | stop checked before actual transport after lock; shared model lock prevents specialists bypassing the one-generation budget; no new call after cancellation; bounded parent admission prevents replacement accumulation |
| Orchestrator._execute/_run_step/_plan/_aggregate | <=8steps, validated1..4workers; copied ContextVars to every wave | cancel before every wave/child/planner/aggregate; queued work cannot start models after stop; parent retains ownership until executor children settle |
| safety.confirm -> ConsentHandoff -> _confirm_here | one prompt/request; physical input serviced by interface caller, not critical worker | cancelled Brain worker exits while physical caller may remain pending; caller IDs retained in shutdown report; late yes cannot write |
| Agent tool loop / registry.dispatch / strict_write / WindowsWriter | per-request tool lock, fresh token checks and unchanged native scoped/single-use gate | only reviewed writer mutates;18other mutations remain isolated; existing intent/reconciliation hooks carry same request ID into ledger |
| files.list_dir/read_text_file/find_files | ordinary file syscall can be uninterruptible; owner remains bounded/tracked | directory listing1000entries, reads2000chars, bounded iterative search that does not follow symbolic directory links<=2000dirs/1000entries per dir/50matches with per-entry checks; existing broad read policy remains V4-014 |
| memory.manager.capture_async/_capture | inside request scope capture executes on owned request lane, not a new background thread | cancellation before extraction/persistence and every fact; direct trusted out-of-scope capture gets one in-flight thread per manager with lock acquired BEFORE spawning |
| UnifiedSession._submit_scoped/CoreHost.submit/cancel/close/_unload_idle | existing host slot/lease plus same deadline/Event scope; explicit T1/Qwen/auto policy unchanged | foreign cancel/close/unload outside control lock, cancel callback at most once/request, close idempotent, idle cleanup one owner; native fixtures and control-lock test |
| native T1 and Qwen inference | T1 cooperative between kernels; Qwen original owned-server kill/reap | existing compatibility/transport/lease tests; no weight/model download or actual neural inference here |
| older shell/task helpers, isolated app/browser mutations | not model-facing execution strategies | existing default-deny guards retained; no generic subprocess wrapper or permission fallback |

Class A loops are cooperative; Class B uses only existing native cancellation; bounded pure validation does not justify Class C process isolation. Class D native writes retain original intent/grant/commit/unknown logic. Class E network/input/file/SQLite/callback waits are retained owners with bounded admission, never declared forcibly stopped. Counts are per application process; external manually launched programs are not Brain-owned model-tool workers.

Terminal/UI appearance and model-routing flags stay unchanged. Interface utility buttons/weather/hotkeys are explicit human UI facilities, not model tool dispatch. Direct hostile Python/private-helper invocation is not a supported sandbox boundary. All currently model-facing request entries listed above now have admission/ownership or the existing CoreHost slot; no deferred Phase09 migration is used to excuse the previous default-route gap.
