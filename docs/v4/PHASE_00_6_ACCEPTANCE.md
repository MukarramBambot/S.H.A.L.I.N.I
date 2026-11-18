# Phase00.6 acceptance

2026-11-19. **PARTIAL overall — verified minimal Windows CPU Core; remaining optional/platform gates BLOCKED.**

| Gate | Result |
|---|---|
| Prior security checkpoint | PASS:2c2a4f8 and Phase00.5 fingerprint verified; authorization isolation unchanged. |
| Minimal Core dependencies | PASS: psutil only, separate hashed dev/bootstrap graph; no neural/GPU/GUI packages. |
| Clean install | PASS: two fresh venvs, offline hash-enforced wheel installation, pip check, model-free runtime probe and actual setup script exercised. |
| Unit/integration regression | PASS constrained:149passed/1privilege-skip/6training-deselected;45subtests; five neural cases uncollected. |
| Hash/provenance/error guards | PASS: all eight hashes matched PyPI, no yanked artifacts, corrupt cache and bad lock refused, existing venv preserved. |
| Licenses/advisories | PASS for eight exact locked distributions: recorded licenses/files; no current PyPI/OSV entries returned. Vulnerable old pip candidate rejected; working environment intentionally unchanged. |
| Optional T1/GUI/browser/voice/research/full legacy | BLOCKED: profiles documented separately, not fully resolved/locked/clean-tested; T1 host prerelease evidence is not deployment acceptance. |
| Other interpreters/Linux/ARM64/physical target | BLOCKED/UNVERIFIED: only CPython3.14.4 Windows AMD64 tested; G6 remains blocked, Phase08 unstarted. |

**V4-003 is resolved only for the declared minimal Core profile, and remains open for optional/full deployments.** No blanket release/dependency closure. The historical root manifest keeps its dependency expressions; comments now direct readers to the verified profile. Existing environments/user files are preserved. No application runtime, routing defaults, authorization policy, model assets or databases were migrated. One resource test fixture was corrected for Windows venv process ownership; no lease runtime change.

Deliverables: requirements/README.md; three direct input manifests; three complete target hash locks and artifact record; separate optional-profile documentation/experimental input; stdlib lock/fetch/audit scripts and PowerShell setup; dependency audit, clean tests, JSON evidence and this acceptance. No uv/pip-tools/framework migration was necessary. Optional capabilities remain subject to existing security isolation and their own deployment acceptance.

Rollback: review changes and revert the commit containing this report rather than resetting/cleaning user work. No installed user environment needs rollback. QA venvs/wheels are isolated temporary artifacts; do not delete an existing environment by a computed path. Reverting only packaging/docs/test-fixture changes does not reopen00.5 authorization controls. This commit ID can be obtained with `git log -1 --format=%H -- docs/v4/PHASE_00_6_ACCEPTANCE.md`.

Next recommended work: independently resolve and test the desired optional CPU profile/interpreter, or continue minimal-Core architecture under its declared profile. Keep those optional gates blocked until evidence exists. **STOP: Phase01 and further milestones have not started.**
