# V4.0 Phase 00 acceptance

**PASS — audit scope complete, runtime unchanged.** 2026-11-19. This is not V3.1/V4 release approval. Phase01 has not started.

| Gate | Result |
|---|---|
| Recovery/branch/user work | PASS: codex/v4-phase00-audit from bba22456763a8e28a1e6a2562f711a500c1edae4; seven pre-existing untracked files excluded. |
| Four surfaces, Core, model, storage, trust/task/cancel trace | PASS: repository audit and matrix identify unified and compatibility paths. |
| Defaults and previous blockers | PASS audit: Core/strict opt-in; Phase07 G6 BLOCKED; Phase08 unstarted. |
| Reproducible constrained baseline | PASS:122 executed,121 pass,1 Windows privilege skip,0 failures/errors; six rebrand passes. Six training-dependent exclusions. |
| Actual backend/resources | PASS Core5/16GB observations only; both existing-weight CPU backends measured. |
| Security/storage/errors/duplication | PASS audit: confirmed legacy issues prioritized without runtime fixes. |
| Behavioral preservation | PASS: documentation/GSD only; no installs/downloads/training/model replacement. |
| Stop | PASS: Phase01 not implemented. |

## Artifacts/checkpoint

Five deliverables are under docs/v4. GSD adds V4-PHASE-00-PLAN.md and V4-PHASE-00-VERIFICATION.md, and appends state/roadmap history. The commit containing this report is the audit checkpoint; obtain its exact ID with `git log -1 --format=%H -- docs/v4/PHASE_00_ACCEPTANCE.md` to avoid a self-referential hash. The initial baseline is above.

The final staged diff contains only nine documentation/GSD files. Prior user-owned files remain untracked and unstaged. GSD plan structure/digest verify the document checkpoint, not behavioral correctness. Full constrained test IDs/runner/hardware evidence are in [baseline](PHASE_00_BASELINE_TESTS.md).

## Remaining risks

Legacy default write authorization and clean dependency reproduction remain release prerequisites. Physical i3 G6 remains blocked; Phase08 unstarted. Older public task upsert lacks project ownership enforcement, dormant shell runner is unsuitable for authorization, legacy cancellation is not unified, and logging/reopen behavior need follow-up. Symbolic-link fixture remains unverified for privilege1314. No physical GUI/voice/LiveKit tests ran here. Six training exclusions are not passes. T1 remains a limited research model. See [defects](PHASE_00_DEFECT_REGISTER.md).

## Recommended Phase01 — not started

First approve a bounded unified-routing/authorization rollout specification: explicit launch defaults/backend selection, secure consent on each surface, legacy execution migration and minimal reproducible dependencies. Tests should prove default-route denial, hash/target-bound approval, cancellation, project isolation and preserved T1/Qwen behavior. Address legacy task ownership within an explicit compatibility plan. Keep SQLite authoritative and preserve historical stores/checkpoints. Do not start a rewrite or training as a consequence of this audit.
