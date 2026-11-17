# Brain V3.1 defect register

| ID | Severity | Reproduction and actual result | Expected behavior / remediation | Evidence and state |
| --- | --- | --- | --- | --- |
| AUD-001 | P2 | Open the historical Brain V1 roadmap or the original build plan. Both resemble current progress without context. V3.1 GSD status omitted three phases. | Link historical plans to the canonical GSD roadmap and list all eight V3.1 phases there. | Fixed in tracked documentation. Screenshot producer remains unidentified. |
| AUD-002 | P1 | Inspect `config.py` and route a default session through `application_session`. Disabled unified mode selects the legacy Agent/Orchestrator. The strict writer flag also defaults off. | Release setup needs an explicit secure text profile and end-to-end verification of its defaults. Preserve compatibility until that release decision is validated. | Open. Verified by source and route tests. Scope is release configuration, with no observed unauthorized action in the audited opt-in Core. |
| AUD-003 | P1 | Run host inventory or inspect `target_results` in the development JSON. The development host is a Core 5 and the target field is null. | Run the full benchmark on the physical i3 / 8 GB laptop. Return device results and failure logs. | Blocked. |
| AUD-004 | P2 | Compare the pinned Phase 07 cold measurements. T1 Core median rose from 14.22 to 16.58 s and cold Dashboard tests timed out. | Profile cold initialization on target. Preserve resource admission and document warm controls separately. | Open. Historical benchmark and audit findings are in the performance report. |
| AUD-005 | P2 | Native symbolic-link fixture requires Windows privilege 1314 and skips on this account. | Run on disposable NTFS with authorized symlink privileges. | Open. Junction coverage passed and is a distinct case. |

Open counts in the audited scope are P0 **0 identified**, P1 **2**, P2 **2**, P3 **0 identified**. Release verification remains gated.
