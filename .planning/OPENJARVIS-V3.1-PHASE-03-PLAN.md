---
phase: v3.1-03
plan: 01
type: execute
wave: 1
depends_on: [v3.1-02]
files_modified: [brain/core.py, brain/application.py, brain/request.py, brain/cognition/reasoning.py, config.py, main.py, voice_main.py, shalini_live.py, voice/livekit_adapters.py, shalini_dashboard.py, shalini_hud.py, shalini_overlay.py, tests/test_unified_application.py, docs/SHALINI_BRAIN_V3_1_PHASE_03_UNIFIED_INTEGRATION.md]
autonomous: true
must_haves:
  truths:
    - "Opt-in text and speech callers submit bounded requests to the existing Core."
    - "Unified mode never falls back after tool denial and reuses the Phase 02 gate."
---

<task type="auto">
  <name>Unify application request routing</name>
  <files>Core, common input adapter, application entry points and verification tests</files>
  <action>Keep existing transports and add a feature-gated per-process Core owner, trusted session envelope and structured result. Allow at most one existing scoped writer proposal.</action>
  <verify>Run the actual CLI, isolated voice transport fixtures, live local backends, authorization and resource checks.</verify>
  <done>Record evidence and limitations. Keep the compatibility path selectable and leave Phase 04 untouched.</done>
</task>

## Approved text-first amendment

2026-11-17. Preserve the voice implementation and its original evidence. For the revised acceptance, add a deterministic typed route for file operations and explicit durable project facts. Keep the existing strict writer and validate both native model paths and text interfaces. Record any unresolved behavior before closing the revised scope.
