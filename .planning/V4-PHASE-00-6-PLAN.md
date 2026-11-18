---
phase: v4-00-6
plan: 01
type: execute
wave: 1
depends_on: []
files_modified: [requirements, requirements.txt, scripts, .gitignore, tests/test_phase07_resources.py, docs/v4, .planning/STATE.md, .planning/ROADMAP.md]
autonomous: true
must_haves:
  truths:
    - "Core runtime and tests install from complete hash-pinned Windows CPU locks."
    - "Optional neural/media dependencies do not enter the minimal runtime."
    - "Untested platform and optional profile gates remain explicit."
---

Baseline2c2a4f879ac796b95712aec24357d5b16f5c451a, existing audit branch. Verified Phase00.5 acceptance/fingerprint; preserve seven user-owned files. No model weights, training or native model inference. Isolated venv/wheelhouse use a new temporary directory.

<task type="auto">
  <name>00.6.1 Inventory and scope</name>
  <files>imports, distribution metadata, manifests, OS/Python and historical gates</files>
  <action>Map direct/transitive dependencies and separate CPU Core from optional profiles.</action>
  <verify>Verify prior fingerprint and document exact tested target.</verify>
  <done>Retain pip unless migration has a concrete benefit.</done>
</task>
<task type="auto">
  <name>00.6.2 Lock and install</name>
  <files>requirements manifests/locks and setup instructions</files>
  <action>Pin wheel hashes, verify upstream artifacts, licenses and advisories; install into clean venv offline.</action>
  <verify>pip check, installed inventory, no neural/GPU/models and failed tampered-hash install.</verify>
  <done>Reproduction does not alter existing environments.</done>
</task>
<task type="auto">
  <name>00.6.3 Test and report</name>
  <files>Core regression/integration tests and three requested reports</files>
  <action>Run non-neural Core tests in clean environment; report optional/platform constraints honestly.</action>
  <verify>Record exact IDs/results, exclusions and resource/platform gates.</verify>
  <done>Update V4-003 scope, commit evidence, stop after00.6.</done>
</task>
