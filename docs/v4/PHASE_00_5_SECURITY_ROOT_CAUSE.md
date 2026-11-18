# Phase00.5 security root cause

2026-11-19. Verified baseline `3a4da7fe98d7a8076e72766080ffe71782d17410`, branch `codex/v4-phase00-audit`. Read all five Phase00 reports and GSD records. Initial Phase00 covered digest matched `v2:sha256:72fb3287b2d141e6a9fb519901ab88f1929a557ca12fa7408fb2e224984b7fe9`. Subsequent appended history is intentionally bound by the new verification record, not retroactively attributed to Phase00.

## Root cause

`tools/files.py:write_text_file` originally called makedirs/open(w) without authorization. `tool` defaulted confirm=False, `registry.dispatch` invoked the raw function, and `Agent.run` used strict authorization only when STRICT_WRITE_TEXT_FILE was true. Both strict and unified flags default false. The four surfaces call application_session -> legacy Orchestrator -> Agent with those defaults; specialist software/data agents expose file writes too. A UI-level confirm flag was never an execution-boundary capability.

Direct function imports, registry-held functions and dispatch all bypassed the opt-in gate. make_folder performed makedirs directly; delete_file performed remove directly despite its UI confirmation metadata. A model-supplied yes/approved field or an earlier unrelated confirmation cannot authorize these operations.

## Reachable mutation inventory

| Family and actual call graph | Initial classification | Current boundary |
|---|---|---|
| Four Ask handlers -> application_session -> Orchestrator/Agent -> registry -> file write/mkdir/delete; direct imported file functions | Critical and reachable | Raw writing removed. Direct writer requires trusted WriteContext/callback; registry denies filesystem mutations. mkdir/delete isolated. |
| Agent general/system -> open_app -> unrestricted name -> cmd /c start | Critical and reachable shell handoff; arbitrary-code exploit not executed | Registered/exported callable isolated, including direct import. |
| Agent/browser -> browser_open/click/type, YouTube convenience functions -> persistent authenticated page | Critical and reachable for unscoped state-changing actions | All navigation/click/type/play actions isolated. browser_read alone remains read-only. |
| whatsapp_send, whatsapp_read_latest -> page navigation/click/typing | Critical and reachable for send; high priority for compound read/navigation | Both isolated. Reading latest chat is not treated as pure read because it navigates/clicks authenticated UI. |
| System power/lock/sleep/cancel_shutdown; web open/search; model remember_fact | High priority, operation authority not bound at function boundary | All isolated; no subprocess/browser/database mutation body runs through these tool APIs. |
| Core typed write/workflow -> strict_write -> WindowsWriter | Previously guarded | Existing authorization reused, no fallback to legacy path. |
| Core apply_reviewed_replacement -> cognitive controller -> PatchEngine -> backup/temp replace/rollback | Critical but isolated from model tools; trusted Python API with explicit reviewed approval/verifier | Not registered/exposed as a model tool or parsed task operation. Preserved; not promoted to a secure untrusted API. |
| SafeToolRunner -> prefix allowlist -> shell=True | Critical but isolated; no production caller found beyond definition/export | Preserved known unsafe development helper, unreachable through current tool registry/Core workflow. No shell commands executed in this milestone. |
| BrainSQLiteStore/MemoryManager/CodeCache; legacy Memory store/capture_async | Medium/high priority app-owned persistence, not an arbitrary target tool | SQLite/WAL/index writes continue inside trusted service APIs. Legacy task ownership issue V4-004 remains; not a file-tool authorization bypass. |
| migrations.py TOON publication; memory/store.py legacy DB copy/backup | Medium priority trusted startup maintenance | Preserved, no new migration performed; failure handling debt remains. |
| resources/budget.py model lease file; model_manager.py directory setup | Trusted runtime storage | Configured/internal paths, no model-controlled arbitrary file target; unchanged. |
| Dashboard action(screenshot) -> assets/shots mkdir/ImageGrab.save; fixed UI launch buttons; Overlay action buttons | Explicit human UI actions, high priority future permission-contract work | No model tool route to these callbacks found; JS answer rendering uses textContent (HUD static template then textContent). No screenshots or real button actions executed. Not a sandbox claim against hostile JS/process code. |
| voice/tts.py and livekit_adapters.py temporary WAVs; make_wallpaper.py output | Trusted optional media/tooling paths | Fixed temporary/configured outputs, not model-selected arbitrary destinations. Physical voice/LiveKit not exercised. |
| transformer/experiment.py and research/stage_a_experiment.py checkpoints/results | Isolated explicit research commands | Not production text tools; no training/inference/research run authorized or performed. |

This inventory covers application filesystem sinks found by source search and their callers, including SQLite and browser-owned profile state. Internal persistence/cache/temporary media is not a user-granted arbitrary file-write service. Python callers that can replace code/config/registry or invoke os.open already have process authority; the threat boundary is model content and unprivileged legacy tool invocations, not hostile Python plugins.

## Actual diagnostic evidence

Before isolation, mocked dispatch(open_app, unreviewed name) reached `['cmd','/c','start','',name]`; mocked browser_type(submit=True) reached Enter and browser_click reached click without authorization. These prove reachable handoffs, not actual shell exploitation or external effects. After isolation, tests enumerate every registered mutator and call both dispatch and its exported callable with forged approval kwargs: authorization_required, no mutation body. No live shell/browser/network side effects were used to prove containment.

Eight explicit read-only registrations, one strict writer and eighteen isolated registrations were present. New registrations default to isolation. No equivalent critical mutation bypass was found in the reviewed model-facing registry after containment; isolated development helpers remain unsafe for future exposure.
