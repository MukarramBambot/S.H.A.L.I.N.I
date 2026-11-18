---
phase: v4-00-5
status: passed
covered_files:
  - brain/agent.py
  - tools/registry.py
  - tools/files.py
  - tools/strict_write.py
  - tools/system.py
  - tools/memory_tools.py
  - tools/browser.py
  - tests/test_strict_write.py
  - tests/test_legacy_authorization.py
  - docs/v4/PHASE_00_5_ACCEPTANCE.md
  - docs/v4/PHASE_00_5_AUTHORIZATION_DESIGN.md
  - docs/v4/PHASE_00_5_FIX_LOG.md
  - docs/v4/PHASE_00_5_SECURITY_ROOT_CAUSE.md
  - docs/v4/PHASE_00_5_SECURITY_TESTS.md
  - docs/v4/PHASE_00_DEFECT_REGISTER.md
  - .planning/V4-PHASE-00-5-PLAN.md
  - .planning/STATE.md
  - .planning/ROADMAP.md
covered_digest: "v2:sha256:84cf5aeea17d4c4283e3880b7c3d318b614b530a334e5bc024a2feb2e1a684ef"
behavior_unverified: 3
behavior_unverified_items:
  - truth: "Native Windows symbolic-link refusal"
    test: "Run strict fixture with authorized symlink privilege."
    expected: "Refuse link without modifying target."
    why_human: "Current account lacks1314; junction refusal passed separately."
  - truth: "Physical four-surface, voice and i3 acceptance"
    test: "Run separately authorized physical acceptance."
    expected: "Record actual hardware/GUI/audio outcomes."
    why_human: "Not performed here; G6 still blocked and Phase08 unstarted."
  - truth: "Excluded neural/training tests"
    test: "Separately authorize neural verification outside this security milestone."
    expected: "Record actual results, never treat exclusions as passes."
    why_human: "Six training IDs deselected; five StageA cases not collected; no neural inference permitted."
---

# Phase00.5 verification

PASS by secure isolation of unsupported legacy mutations.149pytest passes,1skip,6deselected,45subtests; five StageA cases uncollected; six rebrand passes. No training or native inference. Eight read-only registrations, sole strict writer and eighteen isolated registrations. No full feature-parity or sandbox claim.

Initial Phase00 fingerprint verified before appending history. Current digest covers source/tests, five reports, appended defect status, plan and GSD state/roadmap. Defaults/config/requirements/models unchanged. Seven pre-existing untracked user files excluded. Phase00.6/01 not started. See docs/v4/PHASE_00_5_ACCEPTANCE.md and PHASE_00_5_SECURITY_TESTS.md.
