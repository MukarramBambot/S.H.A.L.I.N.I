# Phase03 final acceptance

2026-11-21. Baseline10daefaade7440f811291396f95fe40f9497a71e, codex/v4-phase00-audit. Explicit current directive authorizes03; no Phase04 started. No standalone02.5acceptance exists: its actual numbered task criteria were separately traced/verified, not inferred from broader02PASS. See BACKEND_AUDIT.

| Gate | Verdict / evidence |
|---|---|
| Phase03 | **PASS** for secure opt-in backend integration on the declared minimal Core plus existing-host T1 proof of concept |
| Backend contracts | **VERIFIED**: immutable/versioned generation/capability/identity/chunk/config/health protocols, invalid/unsupported values rejected |
| Registry | **VERIFIED**: trusted explicit registration/allowlist, duplicate/protocol/unknown/unauthorized family rejected; t1 only by default |
| SHALINI-T1 adapter | **VERIFIED**: genuine existing trained weights, exact tokenizer/native output equivalence, native text streaming and actual buffered mode; no training/download/fake inference |
| Loading security | **PASS** on tested Windows NTFS: approved root, rooted-relative/traversal denial, pinned manifest/weights, native ancestor/final-name/reparse/hardlink checks, bounded safe snapshots and original non-pickle loader |
| Streaming/buffering | **VERIFIED**: same lifecycle metadata/sequence, bounded overflow cancellation, no late output, exactly one terminal, failed partial output unverified |
| Cancellation | **VERIFIED** for cooperative/native Event and bounded stateful ownership, not hard TensorFlow-kernel preemption; atomic cancel/cleanup handoff and retained unsettled resources |
| Resource admission | **VERIFIED**: existing CPU governor/lease plus exclusive shared-governor owner, one model/one generation, bounded queue/context/output/events; actual low-RAM cold load refused without weakening limits |
| Failure recovery | **VERIFIED**: safe init/stream failure cleanup and fresh-request recovery; unsettled callback/iterator/unload blocks replacement; no model fallback/replay |
| Security | **PASS** within reviewed trusted-Python model-facing boundary; authorization/claim/replay/tool policies preserved |
| Phase04 readiness | **READY for separate review/authorization only**; production/optional-runtime/physical-target gates below remain open |

## Tests and actual integration evidence

Baseline reproduced346passed/0failed/1skip/6deselected,45subtests in38.46s. Final full ordinary locked minimal Core **401passed/0failed/1skip/6deselected,45subtests in36.56s**;55new cases and no missing old case IDs. No budget plugin. Unit invalid-artifact tests require no model/TensorFlow. Same original privilege1314skip, six excluded training cases and five uncollected StageA cases. No original tests edited. Exact commands, IDs, development errors and scope are in PHASE_03_TEST_RESULTS.json. Ten Python AST parses, pip check, GSD3tasks, whitespace and six host rebrand checks pass.

Real optional host TensorFlow2.22.0rc0/NumPy2.4.4 loads existing25,824parameter checkpoint through the new coordinator-backed adapter. Prompt abc gives dabcdabcdabcd, matching original native output/tokenizer;10warm outputs and single-terminal streams,5real cancellations/recovery, real buffered output and clean unload/lease release verified. Manifest/tokenizer/weights before-after hashes identical. Raw real measurements in PHASE_03_REAL_T1_RESULTS.json.

A cold-load repeat after final atomic handoff/config hardening was correctly refused resource_limit: available RAM observed afterward662.17MiB, below unchanged706MiB cold admission need. The negative probe is retained, not a successful execution. After natural recovery to1126.8MiBavailable, the FINAL-CODE genuine probe completed streaming/buffering/5cancellations/recovery/unload with unchanged limits. No synthetic monitor or process killing used. This verifies both positive integration and real low-RAM refusal; it does not promise the host can always cold-start T1. Optional dependency clean installation is not newly verified or silently required by the minimal Core.

## Performance, compatibility and remaining defects

Actual Core 5 210H/12logical CPUs/16,788,951,040bytes RAM, Windows11 build26300/CPython3.14.4; precise p50/p95/source/conditions in PHASE_03_PERFORMANCE. Fresh-process first generation includes TensorFlow import; warm generation is a short synthetic prompt, not coding quality or representative throughput. TensorFlow allocator/runtime RSS persists after model references drop. No physical i3/8GB, external model, physical GUI/audio/LiveKit or new release acceptance.

New code uses standard library/existing modules; dependency manifests/locks unchanged, no installations, downloads, training, new native/GPU engine or production defaults. Eight runtime paths and two test/probe paths are in PHASE_03_STATIC.json and architecture report. New service is explicit backend_runtime model-route composition; legacy/CoreHost/Qwen/T1 callers remain compatible and do not silently migrate. Registry permits no external fallback by default. No model text invokes tools or claims verified effects; SQLite remains authoritative and finite identity rollout disabled. Read-only production inventory again shows no V4 tables/migration.

Remaining IDs: **V4-002(P1)** physical G6/old release gate; **V4-003(P1 optional scope)** clean locked optional T1/full/platform deployment; **V4-006(P2)** privileged symlink/NTFS portability; **V4-007(P2 CONTAINED)** native import/kernel/physical IO may retain a bounded owner; **V4-010(P2)** T1 research capability, no coding replacement claim; **V4-011(P3)** TF residency/cold start/no KV cache and representative/target measurement still needed. V4-004/005trusted dormant helpers, V4-008/009diagnostics/reopen, V4-012legacy duplication and V4-014broad read visibility retain prior scopes/priorities; not silently closed. V4-015 technically VERIFIED, production adoption still separately gated. Current low headroom is expected admission refusal, not a permission to lower reserve or kill unrelated apps.

No critical new reachable authorization/replay bypass or unbounded model-worker path found. Larger research models, alternative inference frameworks, unsupported artifact filesystems and full optional deployment need separate acceptance. Seven pre-existing user files untouched/untracked. Commit is the Git commit containing this report/final reply; no self-referential hash. STOP after03. Phase04 is not started.
