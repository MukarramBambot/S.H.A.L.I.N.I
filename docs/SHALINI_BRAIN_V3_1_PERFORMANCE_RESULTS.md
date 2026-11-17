# Brain V3.1 performance audit

Core 5 210H, 12 logical CPUs, 16,788,951,040 bytes installed RAM, Windows 11 x64 build 26300. CPU-only inference used the existing Phase 06 T1 checkpoint and Qwen GGUF. The actual i3-1215U / 8 GB target remains unavailable.

The [Phase 07 matched comparison and raw JSON](SHALINI_BRAIN_V3_1_PHASE_07_ACCEPTANCE.md) retain the measured 30.92 to 290.72 tokens/s paired T1 warm improvement, 33.07 to 4.06 ms paired first-token change and 14.22 to 16.58 s cold Core regression. The four-second provisional startup aim remains unmet in that matrix. Source inspection identified cold TensorFlow initialization in the first neural request and first-call graph tracing. Typed deterministic routes now avoid both. Initial cold Dashboard attempts timed out in the earlier matrix. Warm-runtime GUI probes isolate application behavior from TensorFlow import; they do not establish cold target readiness. A fresh matched cold optimization experiment remains pending.

Fresh capability probes measured T1 cold Core construction at 5.77 s and Qwen at 0.87 s, with process peaks of 476,430,336 bytes for T1 and 628,621,312 bytes for the Qwen child. These are individual capability runs with different workloads from the Phase 07 matrix. Native child cleanup after owner exit took 102 ms.

Dashboard, HUD and Overlay displayed their first model replies in 3.17 s, 5.15 s and 4.51 s from window probe start. TensorFlow pre-initialization took 7.33 s, 7.23 s and 8.40 s respectively before those timers began. [Raw development audit measurements](benchmarks/shalini-brain-v3.1-master-audit.json)

Run the [target-device PowerShell block](SHALINI_BRAIN_V3_1_PHASE_07_ACCEPTANCE.md#reproducing-on-the-target-laptop) unchanged on the physical target. Return its JSON and any failure output before assessing RAM, paging, repeated execution or cold startup improvements there.
