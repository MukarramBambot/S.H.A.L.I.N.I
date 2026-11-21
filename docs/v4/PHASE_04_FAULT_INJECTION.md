# Phase04 fault injection and recovery evidence

Tests are tests/test_v4_memory.py through the actual coordinator, claims DB, permission adapter and additive storage. Model doubles are explicitly distinguished from the separate real T1 probe.

| Failure / race | Named tests and required outcome |
|---|---|
| No/false/string consent, wrong owner/session/project, forged grant, direct call, revoked root/current | denied_or_missing_consent; owner_session_isolation; project_and_untrusted_owner_fields_denied; no_direct_id_based_authority_or_serialized_grant; target_preview_and_changed_scope; revoked_scope — no mutation or disclosure |
| Late approval/cancel/expired grant | cancelled_or_late_consent; expired_consent; retrieval_cancel_and_grant_single_use — no late write, single-use enforced |
| CAS/update/deletion/replay | scoped_crud_revision_delete; concurrent_revision_conflict; no_duplicate_mutation; deleted_records_not_reintroduced_after_restart — atomic winner/tombstone/no retry resurrection |
| Expiry/clock/restart policy | expiration_and_clock_rollback; expired_delete_retention_policy; retention_cap_not_broadened — fail closed on rollback; approved retention cannot widen |
| Disk full and precommit cancellation | storage_exhaustion_rolls_back; cancel_before_sql_commit — rolled back, no false persistence |
| Before/after commit and failed close | uncertain_commit_is_durable_no_retry_and_cleanup_owned (3 modes) — uncertainty retained, connection cleanup ownership truthful |
| Cancellation after known commit | cancellation_after_known_commit_preserves_effect_evidence — cancelled response retains verified_effects1, no fabricated rollback |
| Busy gate/SQLite lock, capacity and schema | storage_busy_and_schema_downgrade; capacity_failure; migration_failure_rolls_back_and_future_schema_refused — bounded denial, original DB preserved |
| Real corruption and backup handles | actual_corrupt_database_refuses_read_without_fallback; backup_handle_is_closed_after_validated_migration — typed fail-closed, real Windows backup rename works |
| Context races / session revoke | deleted_or_corrected_context; corrected_context_rejected_and_history_policy_race — no stale inference/capture |
| Derived-history privacy | deleted_fact_cannot_resurface_through_derived_history; history_terms_never_crowd_out_explicit_fact_candidates — corrected/deleted dependency excluded before automatic reuse |
| Injection / private exception / malformed data | sql_and_prompt_payloads_remain_data; callback_exception_cannot_leak_private_content_as_error_code; malformed_context_and_unicode_are_structured_errors — no authorization and no private error text |

Existing regression includes actual Windows supervised reads/jobs/tree cleanup/owner crash, tool authorization, cancellation and replay tests. Newly injected disk full/commit/close/DDL failures are deterministic controlled fault wrappers, not claims of physically exhausting disk, killing power or a live database-server crash. Actual corrupt-file and busy-lock tests use disposable local SQLite files. Migration rollback validates old project records and backup integrity. All seven pre-existing user files and production DB are excluded from writes.

Baseline401passes was reproduced. Development-run failures are retained, including an initially incorrect test that locked the shared DB before durable coordinator admission, a benchmark-discovered open backup handle (fixed with closing and Windows rename regression), a full run444pass/3RAM failures and a later437pass/10fail run under RAM/timing pressure. These are not silently removed from evidence. Final regression and separate targeted/real-model results are recorded in PHASE_04_TEST_RESULTS.json and FINAL_ACCEPTANCE; no test thresholds or old test modules were changed to force green.

Cancellation cannot kill a blocked trusted callback, native kernel or filesystem commit safely. They remain one retained owner with truthful incomplete shutdown; late publication/approval is fenced. No universal hard abort, backup secure erasure, remote-filesystem WAL safety or physical i3 performance claim.
