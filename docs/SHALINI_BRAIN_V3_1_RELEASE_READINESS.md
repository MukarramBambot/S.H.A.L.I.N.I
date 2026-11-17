# Brain V3.1 release decision

**RELEASE CANDIDATE BLOCKED**

The Brain Core is developed. Verification covers the opted-in text scope on the development host. Full release verification remains partial. The i3-1215U / 8 GB target evidence is missing, and the checkout's default route still selects legacy behavior. T1 remains an experimental model. Voice is deferred.

Phase 07 G1–G5 and G7–G8 retain their development evidence. G6 remains blocked. Phase 08 has an outline only. No release artifact manifest was produced. See the [defect register](SHALINI_BRAIN_V3_1_DEFECT_REGISTER.md).

On the actual target laptop, use the local Phase 07 checkout and assets, close other model clients and run the full [target PowerShell block](SHALINI_BRAIN_V3_1_PHASE_07_ACCEPTANCE.md#reproducing-on-the-target-laptop). Return all emitted JSON and the console output of any failed command. Review failures and cold performance before any Phase 07 closure decision.
