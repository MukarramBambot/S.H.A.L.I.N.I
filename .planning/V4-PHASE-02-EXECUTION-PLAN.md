---
phase: v4-02
plan: 05
type: execute
wave: 1
depends_on: []
files_modified: [brain, agents/orchestrator.py, memory/manager.py, main.py, shalini_dashboard.py, shalini_hud.py, shalini_overlay.py, tests, docs/v4, .planning]
autonomous: true
must_haves:
  truths:
    - "Real legacy application calls share the existing bounded lifecycle."
    - "Cancellation fences provider returns, tool dispatch and background memory capture."
    - "Shutdown reports retained owners; no unsafe worker kill or model change."
---

Verified29fc602, codex/v4-phase00-audit. Seven user files excluded. Only02 execution, no03. Reuse current coordinator/SQLite/authorization, no new scheduler or process framework.
<task type="auto">
<name>02.13 Trace actual call sites</name><files>Application, Agent, Orchestrator, provider, memory and four UI paths</files><action>Rank actual unbounded pools/callbacks and missing cancellation checks.</action><verify>Inventory real entry points and owned boundaries.</verify><done>Preserve model selection and UI appearance.</done>
</task>
<task type="auto">
<name>02.14 Implement call-site containment</name><files>Scope propagation, legacy session boundary, real loops/provider/tool/memory/UI close</files><action>Share existing coordinator, bound legacy admission and propagate one request deadline/token.</action><verify>Faults at actual call sites, late mutation denial, no worker accumulation.</verify><done>No uncertain replay, automatic provider substitution or arbitrary thread kill.</done>
</task>
<task type="auto">
<name>02.15 Verify evidence and commit</name><files>Tests, benchmark, seven reports, defect/GSD history</files><action>Run regression/security/replay/static checks and actual-host benchmark.</action><verify>Truthful gate, exact tests and containment limitations.</verify><done>STOP after02.</done>
</task>
