# Phase04 exception mapping

Public output contains stable code only; raw exceptions/content stay out of responses. No new uppercase duplicate exception hierarchy. Existing failure-policy contracts are reused. No automatic memory write retry.

| Requested category | Actual code | Trigger / recovery / ownership |
|---|---|---|
| ACCESS_DENIED / CONSENT_EXPIRED | memory_access_denied | revoked binding, late/false consent; fresh authorized request only; no effect |
| SCOPE_MISMATCH | memory_scope_mismatch | fixed trusted scope differs; deny, no cross-scope fallback |
| CONSENT_REQUIRED | authorization_required | absent trusted confirmation; obtain valid consent |
| NOT_FOUND | memory_not_found | absent/deleted ID; no resurrection |
| REVISION_CONFLICT | memory_conflict | stale source/CAS; reread and reapprove |
| STORAGE_BUSY | memory_storage_busy |50ms gate/SQLite contention; explicit safe read retry within original deadline only |
| STORAGE_CORRUPT | memory_storage_corrupt | actual invalid file/integrity; stop and operator recovery |
| COMMIT_UNCERTAIN | memory_write_uncertain -> commit_outcome_unknown | commit/observation ambiguity; existing durable claim retains uncertainty, reconcile before retry |
| RETRIEVAL_TIMEOUT | memory_retrieval_failed |250ms SQL VM budget; reject, bounded connection cleanup |
| CONTEXT_OVERFLOW | memory_context_overflow | whole current input plus output exceeds cap; reject |
| TOKENIZER_UNAVAILABLE | memory_tokenizer_unavailable | unsupported model family; no model substitution |
| RESOURCE_ADMISSION_DENIED | resource_limit / legacy BudgetExceededError | original governor reserve; refuse unsafe load, no threshold reduction |
| WORKER_CLEANUP_INCOMPLETE | shutdown_incomplete / memory_shutdown_incomplete | original owner remains retained; no unsafe capacity reuse |
| BACKEND_UNAVAILABLE | existing backend error contract | manager reports load/unavailability; preserve explicit model |
| GENERATION_CANCELLED | cancelled | original token/deadline fences; no late capture, known commits remain reported |
| DEADLINE_EXCEEDED | deadline_exceeded | monotonic original request; never reset in nested calls |

Security severity is high for unauthorized disclosure/write or false commit success; these cases fail closed. Capacity/busy/timeout are availability refusals, not authorization grants. Test coverage is mapped in PHASE_04_FAULT_INJECTION.md and exact regression identities/tracebacks in PHASE_04_TEST_RESULTS.json. Failed native cleanup operation diagnostics remain incomplete for the earlier intermittent worker failures; this is explicitly retained as an acceptance limitation.
