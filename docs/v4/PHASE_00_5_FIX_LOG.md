# Phase00.5 fix log and rollback

Baseline 3a4da7fe98d7a8076e72766080ffe71782d17410, existing codex/v4-phase00-audit branch. Seven pre-existing untracked files preserved and excluded from commit. No training, inference, installs, downloads, migrations or config/default changes.

## Exact source changes

| File | Change |
|---|---|
| brain/agent.py | Strict-disabled file writes and isolated tools return structured denial before dispatch/UI confirmation; existing strict grant path retained. |
| tools/registry.py | Reviewed execution policy, isolated-by-default registration, guarded direct/exported callable, filesystem dispatch refusal, policy query/result helper. |
| tools/files.py | Raw mkdir/open(w)/remove removed; writer delegates to existing strict gate with trusted context; read-only/strict classifications and corrected descriptions. |
| tools/strict_write.py | Reject forged context; classify disk-full/access-denied/interrupted OS errors without paths/retries. |
| tools/system.py | Explicitly classify only get_time/get_system_info read-only; remaining actions inherit isolation. |
| tools/memory_tools.py | Classify recall/search read-only; remember_fact tool isolated (internal persistence unchanged). |
| tools/browser.py | Classify browser_read read-only; action/navigation tools inherit isolation. |
| tests/test_strict_write.py | Replace intentionally unsafe flag-off compatibility expectation with denial; expect specific access_denied for a directory destination. |
| tests/test_legacy_authorization.py | New pytest public/direct/registry/Agent/scoped-grant/error/isolation regressions. |

Five requested security reports, appended Phase00 defect status and GSD plan/state/roadmap/verification complete the checkpoint. Phase00 historical findings remain intact. No changes to entry-point implementations, model backends, weights, requirements.txt or config.py.

## Verification corrections

The first focused run revealed the expected error-contract change for a directory target: access_denied replaces generic filesystem_error. Updated that explicit assertion. A later new default-registration test used a callable Mock without __name__; registration now safely uses the tool name for callable objects lacking it. These failures were corrected before final passing runs; no prior run is represented as a final pass.

## Rollback

Use `git log -1 --format=%H -- docs/v4/PHASE_00_5_ACCEPTANCE.md` to identify this milestone's commit. Review working tree changes first. A reviewed `git revert <that-commit>` reverses only this milestone and preserves the earlier audit/history; resolve any later conflicts rather than resetting/cleaning user work. Reverting restores the original vulnerable execution paths: disable legacy tool use or keep the security patch until reviewed remediation is available. Do not toggle Core defaults as a substitute for the fix. No database/checkpoint rollback or migration is required because schemas and assets were unchanged. Runtime rollout/rollback must separately account for in-flight requests; no hot-patch guarantee is claimed.

Restart existing application processes to load the patched registry/functions. Previously imported callables in an already running process are not retroactively revoked by an on-disk code change. Tests use fresh imports/processes; no existing user application was forcibly stopped.

## Remaining work

Restore any isolated action only through scoped, request-bound authorization with tests. V4-003 reproducible dependencies, V4-004 task ownership, V4-005 isolated shell helper, V4-006 privileged symlink fixture, V4-007 legacy cancellation, V4-008 logging, V4-009 reopen lifecycle and physical G6 remain open. Phase08 unstarted. This milestone stops before00.6/01.
