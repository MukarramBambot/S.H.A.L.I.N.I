# Cancellation operation matrix and call graph

Scope: existing request graph, not every possible hostile in-process Python injection. Identity fields correlate requests; trusted service composition and native permission checks supply authority. The bounded coordinator is opt-in; unchanged production launchers still choose application_session -> legacy Orchestrator/Agent or CoreHost. Those direct APIs do not automatically gain coordinator cancellation.

```text
Terminal / Dashboard / HUD / Overlay
  -> brain.application.application_session (unchanged production default)
     -> legacy Agent / agents.orchestrator.Orchestrator [full legacy scope outside coordinator]
     -> CoreHost -> ShaliniBrainCore -> TaskRun / MemoryManager / model / strict writer
trusted opt-in composition
  -> RequestCoordinator.submit -> SQLiteRequestClaims.claim -> bounded eligible FIFO
  -> request worker -> context checks -> model.stream / core.stream / approved tool plan
cancel / deadline / disconnect / overflow
  -> request Event (persistent intent within process)
  -> pending: remove + durable terminal settlement
  -> active: enqueue once -> one interrupt lane -> adapter.cancel
     -> UnifiedCoreAdapter -> CoreHost.cancel -> Core.cancel_task
     -> ExistingModelAdapter -> T1 Event OR Qwen owned-server interrupt
     -> LegacyCoreAdapter -> Event (provider call can remain blocked)
  -> checks before/after context, before invocation, between deltas and tool steps
strict write: scope -> snapshot -> AWAITING_CONSENT -> trusted callback [stop here if blocked]
  -> recheck token/scope/expiry -> single-use approval -> EXECUTING
  -> native staged transaction checks -> CommitTransaction [not preemptible]
  -> committed evidence -> settle under handle lock -> durable terminal -> one terminal event
```

| Operation/source/function | Caller | Class / effects / authority | Timeout and stop mechanism | Recovery / limitation / evidence |
|---|---|---|---|---|
| lifecycle_runtime.RequestCoordinator._run/_consume/_run_tools | fixed workers | A; orchestration, no grants | request max120s default, checks/Event; bounded output/steps | no new steps after observed stop; tests lifecycle and hardening |
| SQLiteMemoryAdapter.search -> MemoryManager -> BrainSQLiteStore._get_connection | model context; Core also delegates context | E; reads plus existing store maintenance; trusted project binding | checks before/after; store connection10s lock wait, not hard-abortable | active worker remains unsettled if stuck; memory DB fault test |
| SQLiteRequestClaims.claim/finish/inspect | admission/settlement/recovery | E; metadata persistence; bound trusted DB | connection-local busy_timeout50ms; no retry; physical I/O still E | transaction rollback on failure; lock/concurrent claim/interrupted transaction tests |
| ExistingModelAdapter.stream -> shalini_t1_backend._generate/_check_stop/cancel | model/Core | A; model runtime state, no tool authority | existing Event between compute steps, configured deadline | kernel/import not preempted; contract fixtures only, actual neural execution not run |
| ExistingModelAdapter.cancel -> llama_backend.cancel/_interrupt/_complete | model/Core | B; only original owned inference-server process | existing owned process kill, HTTP timers and unload/wait path | original owner retains lease/reap responsibilities; transport fixtures in regression, no actual server run here |
| LegacyCoreAdapter.submit -> Agent.run -> router.chat | Core legacy compatibility | A boundaries/E provider call; forced two offline read tools | Event before/after provider and tool boundaries; transport timeout, no global hard bound | suppress late output; no forced termination; actual adapter fixture test |
| agents.orchestrator.Orchestrator._execute/_run_step | full production legacy route | E/D; executor futures, shared memory/tool state | existing worker cap/transport timeouts, no coordinator token guarantee | outside opt-in completion guarantee;18 registered mutations still isolated; V4-007 remains open |
| safety.confirm / brain.application.terminal_confirm | strict permission gate | E; human input/prompt lock, no grant until literal trusted acceptance | approval lifetime60s checked after return; blocking input itself unbounded | bounded occupied request slots; late True cannot write after cancellation; pending-consent native test |
| tools.strict_write.authorize/commit_approved -> windows_write.WindowsWriter.write_exact | StrictPermissionAdapter/Core | D with A checkpoints; exact native file write, single-use request/root/content-bound consent |60s approval, native transaction <=5s, token checks before stages and commit | staged rollback; once commit entered no kill; unknown -> inspect/no replay; native staging/commit tests |
| tools.system.get_time/get_system_info | reviewed read routes | A boundary/E OS call; no mutation grant | coordinator checks before/after, OS calls not forcibly preempted | no retry loop; read compatibility tests |
| tools.files.list_dir/read_text_file/find_files; search_memory/recall_fact; browser.browser_read | original registry read callers | E; broad reads and existing browser/profile state; reviewed read policy, not project sandbox | existing individual calls, no universal cancellation | not added to lifecycle tool plan; all8 reviewed read tools exercised; V4-014 remains |
|18 isolated registered mutations, including tools.system.open_app/power and filesystem/browser actions | Agent/registry/new tool plan | D; default-deny/authorization_required | no effect admitted | direct and dispatch denied in regression; no new generic approval |
| brain.coding.patch_engine.SafeToolRunner.execute_command | trusted legacy helper, not model route | D/E; shell=True prefix allowlist is unsafe | existing15s subprocess timeout does not prove descendant rollback | V4-005 critical but isolated; never enable or process-wrap as a safety fix |
| workflow.parse_plan / lifecycle validation | admission | C eligible in principle; bounded pure parsing, no side effects | <=4096-char request / <=8steps; already fast synchronous | process isolation rejected as unnecessary; no generic process executor introduced |
| owned interrupt lane -> delegate.cancel | cancellation dispatcher | E if external callback blocks; one hook per request | single fixed lane; no forced thread kill | watchdog/caller do not invoke hook; report live thread + request ID; blocked-hook fault test |

A=cooperative; B=existing provider interruption; C=potential disposable pure worker; D=side effect requiring reconciliation; E=unsafe/unproven hard termination. Classification combinations reflect distinct stages. No provider/library cancellation API is invented from older documentation. No new runtime subprocess worker is claimed.


Completion checkpoint: 2026-11-19, base `a90442a46d5c249da9c8123910e46a519e5b146b`, branch `codex/v4-phase00-audit`. Original Phase02 reports/JSON remain historical evidence; this completion series supersedes their current implementation descriptions. No Phase03 work.


## Master Phase02 replay follow-up (2026-11-19)

Historical results above retained. The single SQLiteRequestClaims implementation now lives in request_claims.py and remains re-exported by lifecycle.py. Opt-in finite signed admission identities, scoped fingerprints/outcomes, atomic migration and replay-safe terminal cleanup are verified in [master acceptance](PHASE_02_MASTER_ACCEPTANCE.md) and [protocol](PHASE_02_REPLAY_PROTOCOL.md).261pass/1skip/6deselected,45subtests;38new replay cases. Default legacy identities remain pinned. Supported cancellation containment unchanged; V4-007 and overall02 remain PARTIAL. No03 implementation or production rollout. Schema migration was exercised only in disposable QA stores; no production database migration executed here.


## Final closure follow-up (2026-11-19)

Historical evidence retained. Current [closure acceptance](PHASE_02_CLOSURE_ACCEPTANCE.md) records286pass/1skip/6deselected,45subtests and25new closure cases. Added durable native intent/outcome/uncertainty, bounded permanent legacy reconciliation and explicitly approved backup/preflight rollout API; production NOT ENABLED. A narrow two-read fallback is opt-in, no mutation/model fallback. V4-007 remains OPEN overall, V4-015 GATED; Phase02 PARTIAL, Phase03 BLOCKED/unstarted. No production data/default/model/package change.


## Execution remediation supersession (2026-11-19)

Historical OPEN/PARTIAL findings above are preserved. Actual default Agent/Orchestrator/factory/provider/tool/memory/input/UI call sites now use bounded lifecycle ownership and cancellation fences. [Final acceptance V3](PHASE_02_FINAL_ACCEPTANCE_V3.md): Phase02 PASS for verified containment, V4-007 CONTAINED, V4-015 technically VERIFIED;317pass/1skip/6deselected,45subtests in the explicit deterministic Core profile and127ordinary targeted passes. Earlier ordinary-full RAM-pressure failure retained separately. Production finite adoption/physical G6/optional profiles remain unaccepted;03 READY for review, not started.
