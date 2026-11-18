---
phase: v4-00-6
status: partial
covered_files:
  - .gitignore
  - .planning/ROADMAP.md
  - .planning/STATE.md
  - .planning/V4-PHASE-00-6-PLAN.md
  - docs/v4/PHASE_00_6_ACCEPTANCE.md
  - docs/v4/PHASE_00_6_CLEAN_INSTALL_RESULTS.json
  - docs/v4/PHASE_00_6_CLEAN_INSTALL_TESTS.md
  - docs/v4/PHASE_00_6_DEPENDENCY_AUDIT.md
  - docs/v4/PHASE_00_6_HOST_INVENTORY.json
  - docs/v4/PHASE_00_6_PACKAGE_AUDIT.json
  - docs/v4/PHASE_00_DEFECT_REGISTER.md
  - requirements.txt
  - requirements/README.md
  - requirements/bootstrap.in
  - requirements/brain-core.in
  - requirements/brain-dev.in
  - requirements/locks/artifacts-win-amd64-py314.json
  - requirements/locks/bootstrap-win-amd64-py314.lock
  - requirements/locks/brain-core-win-amd64-py314.lock
  - requirements/locks/brain-dev-win-amd64-py314.lock
  - requirements/optional/README.md
  - requirements/optional/t1-cpu-experimental.in
  - scripts/audit_brain_dependencies.py
  - scripts/fetch_brain_wheels.py
  - scripts/lock_brain_dependencies.py
  - scripts/setup_brain_cpu.ps1
  - tests/test_phase07_resources.py
covered_digest: "v2:sha256:fc63c347e1527c837c0ee73b67ffc036feffea142a878052d701ade6abc19b0a"
behavior_unverified: 4
behavior_unverified_items:
  - truth: "Optional/full deployment dependency acceptance"
    test: "Resolve/hash/clean-test desired T1/GUI/browser/voice/research profile."
    expected: "Complete compatible graph, licenses/advisories and profile tests."
    why_human: "Minimal CPU lock alone cannot establish optional deployment; gates remain blocked."
  - truth: "Other Python/OS/ARM64 acceptance"
    test: "Create target-specific locks and run native/platform tests."
    expected: "Actual metadata and results for each target."
    why_human: "Only CPython3.14.4 Windows AMD64 was available/tested."
  - truth: "Windows symlink fixture refusal"
    test: "Run authorized strict fixture with symlink privilege."
    expected: "Refuse link without changing target bytes."
    why_human: "Current account lacks1314; junction tests passed separately."
  - truth: "Physical i3 G6 and full release"
    test: "Run actual target benchmark and separately authorized release acceptance."
    expected: "Record actual target measurements and release gates."
    why_human: "No target hardware or physical acceptance here; G6 blocked, Phase08 unstarted."
---

# Phase00.6 verification

PARTIAL overall, minimal Windows CPU Core PASS. Two isolated fresh venvs, real offline setup and hash verification, pip check, model-free runtime probe and149pytest passes/1skip/6deselected,45subtests. Five neural cases uncollected. Five original-environment resource tests and six rebrand checks passed. Bad hashes/corrupt cache/existing environment refused.

Eight exact wheel versions independently matched PyPI; final PyPI/OSV queries returned no advisory entries. Old pip candidate rejected, existing environment not upgraded. Generator output reproduced byte-for-byte from reviewed wheels. No runtime source/default/model/authorization changes; root requirements expressions unchanged (comments corrected). Windows test fixture worker PID corrected. Seven user files excluded.

V4-003 resolved only for declared Core target/profile; optional/full/other-platform gates stay blocked. No training, native model inference or weights downloaded. Phase01 and further milestones have not started. See docs/v4/PHASE_00_6_ACCEPTANCE.md.
