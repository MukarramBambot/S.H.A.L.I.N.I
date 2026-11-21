# Phase04 failure investigation

Original exact tracebacks and test identities: PHASE_04_TEST_RESULTS.json, full-resource-constrained profile. Reproduce with full-command args, or pytest -p tests.execution_plugin -q <test identity>. No original safety thresholds, cleanup checks or assertions removed.

## tests.test_llama_backend.TestLlamaBackend::test_brain_retrieves_project_code_and_memory_for_advisory_generation

Category: RAM admission. Trace reaches real ResourceBudget.check_memory reserve denial. Task-state thread/start failure follows the same guard. Production safety behavior retained; synthetic-headroom regression passes. Exact per-test RAM/PID snapshot was not captured in original run; do not infer a leak or exact available bytes from traceback. Existing model probe was no longer active in this later run. No production fix justified by this evidence.

## tests.test_llama_backend.TestLlamaBackend::test_configured_native_failure_stays_unavailable

Category: RAM admission. Trace reaches real ResourceBudget.check_memory reserve denial. Task-state thread/start failure follows the same guard. Production safety behavior retained; synthetic-headroom regression passes. Exact per-test RAM/PID snapshot was not captured in original run; do not infer a leak or exact available bytes from traceback. Existing model probe was no longer active in this later run. No production fix justified by this evidence.

## tests.test_llama_backend.TestLlamaBackend::test_new_application_request_reloads_stopped_native_backend

Category: RAM admission. Trace reaches real ResourceBudget.check_memory reserve denial. Task-state thread/start failure follows the same guard. Production safety behavior retained; synthetic-headroom regression passes. Exact per-test RAM/PID snapshot was not captured in original run; do not infer a leak or exact available bytes from traceback. Existing model probe was no longer active in this later run. No production fix justified by this evidence.

## tests.test_llama_backend.TestLlamaBackend::test_reviewed_replacement_verifies_rolls_back_and_records

Category: RAM admission. Trace reaches real ResourceBudget.check_memory reserve denial. Task-state thread/start failure follows the same guard. Production safety behavior retained; synthetic-headroom regression passes. Exact per-test RAM/PID snapshot was not captured in original run; do not infer a leak or exact available bytes from traceback. Existing model probe was no longer active in this later run. No production fix justified by this evidence.

## tests.test_brain_task_state.TaskStateTests::test_cancel_and_deadline

Category: RAM admission. Trace reaches real ResourceBudget.check_memory reserve denial. Task-state thread/start failure follows the same guard. Production safety behavior retained; synthetic-headroom regression passes. Exact per-test RAM/PID snapshot was not captured in original run; do not infer a leak or exact available bytes from traceback. Existing model probe was no longer active in this later run. No production fix justified by this evidence.

## tests.test_brain_task_state.TaskStateTests::test_stages_and_tool_budget

Category: RAM admission. Trace reaches real ResourceBudget.check_memory reserve denial. Task-state thread/start failure follows the same guard. Production safety behavior retained; synthetic-headroom regression passes. Exact per-test RAM/PID snapshot was not captured in original run; do not infer a leak or exact available bytes from traceback. Existing model probe was no longer active in this later run. No production fix justified by this evidence.

## tests.test_v4_worker_supervision::test_real_worker_execution_timeout_reaps

Category: worker cleanup. ReadWorkerSupervisor._cleanup returned false; original finally correctly surfaced shutdown_incomplete and retained ownership. Exact failing native operation/PIDs were not logged, so root cause is UNRESOLVED (timing pressure is a hypothesis). Both cases pass in separate ordinary131-test run and synthetic full run. No suppressing patch or increased deadline applied. Existing fault tests retain incomplete cleanup ownership. Further instrumented reproduction required before claiming universal closure.

## tests.test_v4_worker_supervision::test_real_job_kills_descendant_after_worker_parent_exits

Category: worker cleanup. ReadWorkerSupervisor._cleanup returned false; original finally correctly surfaced shutdown_incomplete and retained ownership. Exact failing native operation/PIDs were not logged, so root cause is UNRESOLVED (timing pressure is a hypothesis). Both cases pass in separate ordinary131-test run and synthetic full run. No suppressing patch or increased deadline applied. Existing fault tests retain incomplete cleanup ownership. Further instrumented reproduction required before claiming universal closure.

## tests.test_v4_backends::test_context_and_explicit_selection_fail_before_model[req0-context_limit_exceeded]

Category: collection-time deadline. Two parametrized requests were constructed during module import with120second monotonic deadlines;202.89second run exhausted them before execution. Minimal test-fixture fix builds request from parameter data at execution with same120second budget and unchanged assertions. No production deadline reset/inflation. Independent131-test run passed before correction; final ordinary regression verifies corrected fixture.

## tests.test_v4_backends::test_context_and_explicit_selection_fail_before_model[req1-backend_not_allowed]

Category: collection-time deadline. Two parametrized requests were constructed during module import with120second monotonic deadlines;202.89second run exhausted them before execution. Minimal test-fixture fix builds request from parameter data at execution with same120second budget and unchanged assertions. No production deadline reset/inflation. Independent131-test run passed before correction; final ordinary regression verifies corrected fixture.
