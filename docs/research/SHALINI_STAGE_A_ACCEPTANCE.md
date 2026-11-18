# Stage A research acceptance

**Stage A status is PASS for the bounded development-host research scope.**

Stage A concerns neural research on the measured development host. Phase 07's target-device gate remains open and Phase 08 remains unstarted.

## Gate evidence

| Gate | Evidence |
| --- | --- |
| A1 T1 audited | Reviewed model layers, tokenizer, local manifests, training and inference code. Native baseline reloaded 25,824 parameters and reproduced the stored cyclic losses. |
| A2 Reproducible baseline | Source-controlled fixed-seed runner, split hashes, local checkpoint hash, native timing samples and machine metadata. |
| A3 Executable candidates | MHA, GQA and recurrent-attention hybrid controls, each at 71,088 parameters. |
| A4 Raw experiments | Three final seeds per family, identical token and parameter budgets, held-out record probe and retained pilot results. |
| A5 Selection | GQA chosen as a conservative engineering baseline from the controlled comparison, with MHA speed and hybrid limitations reported. |
| A6 Complete T2 specification | Equations, dimensions, byte tokenizer, parameter calculation, checkpoint contract, state/cache layout, CPU tensor estimates and Micro/Small/Extended configurations. |
| A7 Independence | No external pretrained engine or weights used. Final worker audit hooks deny networking, native child processes and reference-engine artifact access. All weights initialize and train locally. |
| A8 Existing Core retained | Production paths and old checkpoints unchanged. The full regression exercises Core, writer, memory, tasks, backend routing and cancellation. |
| A9 Tests | Stage A shapes, future masking, finite gradients, variable sequence lengths, recurrence reference, numeric serialization and corruption checks passed. |
| A10 Next-stage contract | Micro research inputs, held-out split, explicit CPU/training budgets and acceptance criteria are specified. Broader language training needs a licensed approved corpus. |

## Research limits

The current architecture selection is an engineering choice for the next test. The short structured ASCII corpus supplies no evidence of broad language, reasoning or coding competence. It is insufficient to establish a best architecture for 8 GB hardware or larger models. Additional experiments must separate FFN-capacity effects from head sharing, evaluate a frozen untouched test set, compare incremental state/KV implementations and measure the target laptop.

The recurrent prototype has a small stable state update but its benchmark currently recomputes full prefixes. Its slower times do not prove a fully incremental recurrent runtime would be slower. Native CPU execution and quantization remain future implementation work. TensorFlow CPU is an established numerical backend for all measured results.

The initial pilot exposed a training-pair arithmetic probe, which was corrected before the final matrix. All final runs use the same validation record and deny forbidden runtime access. The pilot remains in the JSON as excluded exploratory evidence.

Stage B is a separate authorization. Stage A does not start Micro training, change the default application backend or close any release milestone.

Full regression ran **128 tests with 127 passes, zero failures and one Windows symbolic-link permission skip**. All six rebrand checks passed. The five Stage A tests cover three matched architectures and the analytical T2 tier counts. The suite emitted an unclosed SQLite connection warning at exit. That warning is outside the isolated research implementation.

Stage B's Micro design and generated-data engineering experiment are ready for separate authorization under the specified input and acceptance contract. General language training is not ready without the additional corpus and evaluation decisions.
