# Phase02 replay protocol test coverage

New tests/test_v4_replay_retention.py uses disposable SQLite roots, injected monotonic/wall clocks and existing model doubles; one native NTFS write test exercises actual strict consent/commit. No model/provider downloads or actual neural inference.

| Requirement | Executed evidence |
|---|---|
| Expiry after pruning/restart | row removed; reopened store rejects original signed identity; new operation has distinct ID |
| Pinned uncertainty/active capacity | expired unfinished/unknown rows survive cleanup, capacity refuses new claim |
| Scope and operation binding | project/user/session/trace/request/content/source/root/backend/context tampering rejected |
| Tool intent | changed tool bytes/route rejected |
| Forgery/invalid values | wrong/non-ASCII signature, NaN/time/window/version changes rejected |
| Clock/policy integrity | clock rollback and policy downgrade refused; failed expiry still commits high-water; concurrent newer floor wins; paused admission resamples time under the writer lock and preserves later observed expiry |
| Old live instance/old SQL | pre-opt-in instance fails policy check; original-column insert rejected by DB trigger |
| Migration | original8-column rows copied and permanent global tombstones preserved; injected exception rolls back DDL/data |
| Concurrent claims | two simultaneous signed submissions produce one winner and one duplicate |
| Coordinator retention | capacity1 handles expire safely while old caller handle remains readable; expired replay denied |
| Storage integrity | writer lock causes no claim; missing metadata/claims/bad key/bad clock fail reinitialization |
| No new authority | unsigned submit denied; signed identity without native consent writes nothing |
| Native no-duplicate write | approved strict write happens once; after expiry/prune/restart old identity cannot overwrite later reviewed bytes |
| Bounded ingress / durable outcomes | oversize input rejected before serialization; outcome from another request cannot attach |

The first replay test run had29passes/1failure: a capacity error masked the more specific expired-identity rejection. Admission validation now precedes retention-cap checks. Focused64passes then passed across the original and first replay cases; subsequent added clock/native/bounds/old-SQL regression cases are included in the final evidence JSON. No original test or runtime authorization threshold was weakened.

Existing lifecycle/authorization suites revalidate cooperative boundaries, blocked cancel hook containment, deadline/overload, partial committed effects, single-use/expiry/overwrite/scope protections, all18 isolated mutations and8 reviewed reads. One privileged symlink skip remains UNVERIFIED. Six training cases are deselected and five StageA neural cases uncollected by Core-only scope. Optional live/manual/cloud/UI/profile scripts are not represented as regression passes.

No new disposable runtime process or IPC was introduced: generic worker-crash/IPC/spawn/descendant tests are not claimed. Existing Qwen owned-server transport and resource/lease cleanup fixture tests run, but no physical native model execution. V4-007's previously documented unsafe-to-preempt operations remain unchanged and bounded/reported as before. Exact commands, final counts and individual case IDs are in PHASE_02_REPLAY_RESULTS.json; benchmark/acceptance are adjacent.
