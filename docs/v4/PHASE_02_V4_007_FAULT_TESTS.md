# V4-007 execution fault evidence

Final complete deterministic profile317passed/0failed/1skip/6deselected,45subtests in17.64s; ordinary execution/replay/authorization subset127passed in4.77s. Exact commands/case IDs are in PHASE_02_EXECUTION_RESULTS.json. All286baseline passes are preserved. New execution-path cases exercise the real Agent/Orchestrator/provider/safety/UI methods with bounded fixtures, not another abstract coordinator-only test suite.

| Actual test | Evidence |
|---|---|
| actual_agent_late_provider_tool_cannot_run_after_cancel | provider held on Event, late tool call discarded, no dispatch, shutdown accurately incomplete until release |
| real_agent_session_rejects_overlap_and_no_worker_replacement | repeated same-owner calls fail busy, one retained active operation |
| cancel_during_actual_legacy_bootstrap_prevents_generation | stop intent before admission prevents a late factory from invoking provider |
| real_terminal_consent_late_yes_cannot_write | input waits on caller; cancelled Brain worker settles before physical input returns; shutdown still reports caller; late yes writes nothing |
| actual_provider_timeout_and_late_response_checks / response_size_limit | socket timeout uses remaining injected clock, late payload rejected,1MiB response cap |
| orchestrator_real_handle_scope_and_cancel_stops_capture | actual handle boundary suppresses memory capture after stop |
| orchestrator_wave_propagates_scope_before_queued_step | copied request ID/Event reaches executor child; dependent step never starts after cancellation |
| memory_capture_is_request_owned_and_cancel_prevents_persistence | no new capture thread under scope, cancelled extraction cannot persist facts |
| real_application_default_identity_and_close_cancel | original factory still returns Agent; application close cancels actual default route and reports unsettled work |
| actual_global_legacy_queue_is_bounded_under_blocked_provider | one executing core lease,16pending, overflow rejected,4fixed coordinator threads, no extra provider call after cancel |
| actual_gui_bridge_rejects_duplicate_callback_during_startup [dashboard/hud] | Ask entry lock rejects overlapping initialization instead of waiting/accumulating callbacks |
| actual_overlay_drops_late_widget_callback_after_close | closed widget receives no late root.after result |
| actual_legacy_gui_routes_use_bounded_agent_and_keep_model_selection | real Dashboard/HUD/Overlay Ask bridge -> real Orchestrator/Agent -> lifecycle; factory plus turn produce6tracked requests |
| unified_cancel_callback_does_not_hold_control_lock_or_repeat | blocked native cancel called once, second cancel/close keeps control plane responsive |
| actual_startup_shutdown_reaps_late_initialized_workers | real lazy-boundary function stops/reaps a runtime constructed after shutdown intent |
| actual_core_idle_close_keeps_single_owner_and_control_lock_free | idle unload owns cleanup, close does not double-close backend; slot remains busy until owner returns |
| actual_file_search_checks_cancellation_between_entries | cancelled scope cannot start search; actual traversal code checks per entry and bounds retained work |
| actual_gui_factory_block_is_admitted_and_late_init_rejected | real legacy factory runs in admitted scope, close reports blocked constructor, late instance cannot handle request |
| actual_provider_crash_is_sanitized_and_admission_recovers | private provider error becomes backend_failure; same owner can use a subsequent explicit request |
| real_legacy_agent_cannot_substitute_provider_in_shalini_only_scope | T1-only scope refuses Agent before any legacy provider call |

Additional actual-entry cases verify SHALINI-only provider refusal, bounded/closed HTTP error bodies, single-generation model serialization across specialist contexts, the shared4-tool budget, per-directory cancellation, retained failed native cleanup, nonblocking concurrent native shutdown callbacks, and reaping late-settled never-dispatched registrations. These are in the exact final case list.

An earlier ordinary full profile had308passes/1failure: test_deferred_commands_and_failed_load_retry observed BudgetExceededError before its intended missing-backend branch. Host available RAM measured624799744bytes after failure and474185728bytes later. Its log is retained, not reported as a pass. The final complete suite explicitly uses the repository's existing v4_budget_plugin for deterministic healthy-budget setup; pressure-injection rejection tests remain active and production thresholds unchanged. This is unit/contract evidence, not hardware model-admission acceptance. The latest127-case actual-execution/security/replay subset also passed WITHOUT that plugin.

Test isolation is explicit: `-p tests.execution_plugin` lazily injects a disposable SQLite store for the newly governed default route, then asserts runtime settlement. It changes no resource threshold, deadline, permissions, caller model choice or legacy implementation. New tests use actual classes and patched transport replies, never weights/downloads.

Development failures were retained and fixed: first existing-suite run283pass/3fail exposed missing no-effect consent verification transition and legacy factory identity compatibility; both were corrected in runtime, not by weakening original assertions. A9pass/1fail new test caught cancellation twice (operation and scope exit); its expected-exception context now surrounds the full scope. A301pass/1fail full run exposed an existing factory-patch import-order artifact in agents.roster; the new GUI test explicitly restores the real Agent class while mocking only its provider. No original test source changed and no failure was hidden by skipping.

Existing tests re-run native consent/single-use/expiry/root/target/rollback, replay/migration/legacy archives/rollout, queue/deadline/unknown outcomes and model/backend compatibility. Existing Qwen kill/reap tests use transport/process doubles; existing lease crash fixture actually owns/kills/reaps a subprocess. No new disposable process, IPC or Job Object is introduced, so new IPC-corruption/spawn/descendant-tree tests are N/A, not fabricated passes. Unsafe shared-state providers/consent/side effects remain bounded in their owners, not forcibly terminated.

One existing Windows symlink privilege1314skip remains unverified. Six training cases deselected; five StageA neural cases uncollected by scope. Actual GUI windows/physical audio/LiveKit/i3/real cloud or neural execution were not performed. Headless tests execute the actual UI bridge methods; physical interface acceptance remains separate. Static AST parse, diff whitespace, rebrand and dependency checks are recorded in adjacent evidence.
