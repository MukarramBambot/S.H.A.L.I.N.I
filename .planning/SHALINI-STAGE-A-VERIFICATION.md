---
phase: stage-a
status: passed
covered_files:
  - .planning/SHALINI-STAGE-A-PLAN.md
  - .planning/ROADMAP.md
  - .planning/STATE.md
  - brain/research/stage_a_models.py
  - brain/research/stage_a_experiment.py
  - tests/test_stage_a.py
  - docs/research/SHALINI_STAGE_A_T1_AUDIT.md
  - docs/research/SHALINI_STAGE_A_ARCHITECTURE_COMPARISON.md
  - docs/research/SHALINI_STAGE_A_EXPERIMENTS.md
  - docs/research/SHALINI_T2_ARCHITECTURE_SPEC.md
  - docs/research/SHALINI_STAGE_A_ACCEPTANCE.md
  - docs/benchmarks/shalini-stage-a-results.json
covered_digest: "v2:sha256:8285006e4152cc783cf0384dd59ff0d19aa96db8fcb76d62c0fe9997f3362f43"
behavior_unverified: 1
behavior_unverified_items:
  - truth: "The inherited native Windows symbolic-link fixture refuses a link."
    test: "Run the existing strict writer fixture on an authorized NTFS root with symlink creation privileges."
    expected: "The writer refuses the link and leaves its target unchanged."
    why_human: "The account lacks privilege 1314. The native junction fixture passed."
---

# Stage A verification

All ten bounded research gates passed on the Core 5 210H development host. T1 loaded its original trained weights, retained 25,824 parameters and reproduced its recorded losses. Three 71,088-parameter architectures each completed three final seeds with 22,400 training targets per seed. The final matched runs restored identical logits and reproduced the corresponding pilot model hashes. Final workers denied the network control and reported zero other forbidden accesses.

GQA is the selected T2 engineering baseline. Its mean held-out loss was 0.5321 versus 0.5498 for MHA and 0.5721 for the hybrid. This small generated-data experiment establishes no broad capability or statistical superiority. The greedy arithmetic probe failed in all nine final runs. The pilot's initial training-pair probe was corrected and preserved as excluded exploratory evidence.

The full regression ran 128 tests with 127 passes, zero failures and one inherited permissions skip. All six rebrand checks passed. Five Stage A tests cover shape, causal behavior, gradients, numeric recurrence reference, variable length, checkpoint restoration/corruption and T2 parameter calculations.

T2 Micro, Small and Extended are formal configurations. Only the 71,088-parameter controls were allocated. No T2 application rollout, pretrained engine, private dataset, native low-level runtime or voice implementation was introduced. Phase 07 remains target-pending, Phase 08 remains unstarted, and Stage B requires separate authorization. [Acceptance](../docs/research/SHALINI_STAGE_A_ACCEPTANCE.md)
