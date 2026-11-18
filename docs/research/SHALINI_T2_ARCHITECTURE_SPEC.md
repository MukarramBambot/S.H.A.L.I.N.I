# SHALINI-T2 research architecture specification

## Decision and scope

The three-seed comparison selects a **GQA decoder as the T2 engineering baseline**. The final mean held-out loss was 0.5321 for GQA, 0.5498 for MHA and 0.5721 for the hybrid. Final median full-prefix throughput at length 128 was 133.8, 113.9 and 70.1 tokens/s respectively. MHA was faster than GQA in the pilot, so the timing rank is sensitive to run conditions. GQA's small validation advantage, reuse of tested T1 operators and smaller proposed K/V cache justify the next experiment. These results do not establish general architectural superiority. [Experiments](SHALINI_STAGE_A_EXPERIMENTS.md)

T2 combines established GQA, RoPE, RMSNorm and SwiGLU with SHALINI's tokenizer, model specification and execution contract. All training begins from random initialization. The original work is the implementation, parameter-budget choices, data protocol, cache contract and CPU evaluation. Scientific novelty is unproven. T2 does not import external pretrained weights, reference backends or model file formats. TensorFlow CPU remains the initial tensor/autograd backend. The large configurations below are specified only. Stage A instantiated only the 71,088-parameter controls.

## Block diagram

```mermaid
flowchart LR
    IDs["UTF-8 byte IDs and BOS"] --> Embed["Learned embedding"]
    Embed --> N1["RMSNorm"]
    N1 --> QKV["Query and grouped K/V projections"]
    QKV --> Rope["RoPE for Q/K"]
    Rope --> Attention["Causal scaled attention"]
    Attention --> Projection["Output projection and residual"]
    Embed --> Projection
    Projection --> N2["RMSNorm"]
    N2 --> FFN["SwiGLU"]
    FFN --> Residual["Residual"]
    Projection --> Residual
    Residual --> Repeat["Repeat L blocks"]
    Repeat --> Final["Final RMSNorm"]
    Final --> Logits["Untied vocabulary projection"]
```

## Mathematical definition

Use batch `B`, length `N`, width `d`, query heads `H`, KV heads `K`, head width `r=d/H`, FFN width `f` and vocabulary `V=258`. Require even `r`, `d mod H=0` and `H mod K=0`. All projection biases are absent. All initial arithmetic and recurrent/cache storage use FP32.

An input token is embedded by `x_t=E[token_t]`, with `E∈R^(V×d)`. RMSNorm is `R(x)=γ⊙x/sqrt(mean(x²)+ε)` with `ε=10^-5` and one learned `γ∈R^d`. Each decoder block computes

```text
u = R1(x)
Q = u Wq                  Wq has shape d × d
K = u Wk                  Wk has shape d × (K r)
V = u Wv                  Wv has shape d × (K r)
Q_rot, K_rot = RoPE(Q, K, absolute_positions)
A_h = softmax(Q_rot_h K_rot_group(h)^T / sqrt(r) + causal_mask)
h = x + concat_h(A_h V_group(h)) Wo
z = R2(h)
x_next = h + ((z W1) ⊙ SiLU(z W2)) W3
```

`Wo∈R^(d×d)`, `W1,W2∈R^(d×f)`, `W3∈R^(f×d)`, and `group(h)=floor(h/(H/K))`. The causal mask is zero where the key position is no later than the query position and negative infinity elsewhere. The implementation uses the existing FP32 negative masking constant. No padding is supported in the initial fixed-length training contract.

RoPE rotates paired head coordinates `(2j,2j+1)` by `t·10000^(-2j/r)`. It has no learned parameter. Positions restart at zero on a new request. After `L` blocks, logits are `R_final(x) Wout` with untied `Wout∈R^(d×V)`. Initialization follows the existing Keras Embedding/Dense defaults with an explicit seed and the framework version recorded.

The objective is mean next-token cross entropy over valid target bytes and EOS. BOS supplies input context only. Fixed-length sequences require no padding mask. A variable-length dataset must define target and attention masks explicitly before use. Greedy decoding takes argmax. Temperature sampling uses a per-request seed and step index. EOS or the output/context budget ends generation. Streaming decodes bytes incrementally and follows T1's replacement policy for invalid UTF-8/display control bytes.

## Configurations and parameter formula

For untied embeddings, the exact parameter formula is

`P=2Vd + L[(2+2K/H)d² + 3df + 2d] + d`.

The terms count embeddings/output, attention projections, SwiGLU, two per-block norms and the final norm. Formula tests check each tier without allocating its weights.

| Tier | L | d | f | H | K | Context N | Parameters |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stage A GQA control | 2 | 48 | 112 | 4 | 2 | 256 | 71,088 |
| Micro | 4 | 128 | 352 | 4 | 2 | 1,024 | 804,480 |
| Small | 8 | 384 | 1,024 | 6 | 2 | 1,024 | 12,787,584 |
| Extended, optional | 12 | 512 | 1,408 | 8 | 2 | 2,048 | 34,093,568 |

Only Micro is proposed for the next training stage. Small and Extended need independent budget approval and comparative evidence before allocation. Context values are design limits, with no demonstrated long-context quality at these sizes.

## Tokenizer and checkpoint contract

Keep T1's version-1 UTF-8 byte vocabulary exactly. Its serialization must match the fixed manifest, with IDs bounded to 0–257. No unknown ID or padding ID is introduced. Byte-level encoding avoids out-of-vocabulary input but is expensive for multilingual context length. A future learned tokenizer requires a new vocabulary/checkpoint version and separately trained embeddings.

Stage A candidate checkpoints use `stage-a-candidate-v1`, bounded JSON and uncompressed numeric NPZ with a SHA-256 digest and known shape/dtype validation. They are separate from T1 checkpoints. The intended Micro training format will identify `shalini-t2-gqa-v1`, config, tokenizer identity, tensor layout version, data/split hashes, seed, training step, optimizer/scheduler state and artifact hashes. Publish by same-filesystem atomic rename, refuse overwrites and validate all array headers before tensor allocation or assignment. No executable deserialization is permitted. Stage B must implement this versioned training format before running Micro.

## Inference and cache layout

The executable Stage A path is full-prefix graph execution. A future optional incremental cache must have, per block, key and value arrays `[B,K,C,r]`, an active length `0..C` and an absolute next position. Store already rotated keys and unrotated values. Prefill computes the whole prompt once. A decode step projects only the new token, rotates its Q/K at the active position, appends K/V and attends to exactly the active prefix. An all-or-nothing request owns the cache. No cache survives cancellation, failure, model unload, checkpoint change or a new unrelated prompt. Reject position/output overflow before writing cache entries. Never wrap positions or silently evict tokens.

At FP32, cache bytes are `2·B·L·C·K·r·4`. At batch one the proposed Micro cache is 2 MiB, Small 8 MiB and Extended 24 MiB. These are analytical layouts. Correctness and speed of an incremental implementation remain unverified.

| Tier | FP32 parameter bytes | Proposed FP32 KV cache | One FP32 attention score array at maximum N |
| --- | ---: | ---: | ---: |
| Micro | 3,217,920 | 2,097,152 | 16,777,216 |
| Small | 51,150,336 | 8,388,608 | 25,165,824 |
| Extended | 136,374,272 | 25,165,824 | 134,217,728 |

These tensor sizes exclude framework memory, allocator retention, activations, temporary copies and optimizer buffers. Full training needs gradients and optimizer states in addition to weights. The Stage A process measurements include TensorFlow and should be used for runtime planning. A provisional Micro active-process allowance of 650 MiB and 256 MiB system reserve is a next-stage target, not a proven target-device result.

## Native runtime and quantization

The initial runtime is framework-backed custom CPU inference. A future standalone kernel path needs matrix multiply, RMSNorm reductions, SiLU, stable softmax, RoPE, cache append and sampling. Define tensor names, row-major dimensions and reference FP32 outputs before implementing C++ or another low-level backend. Independent native execution has not been demonstrated for T2 in Stage A.

Evaluate per-output-channel INT8 projection weights only after an FP32 Micro baseline and calibration dataset exist. Keep norms, rotary positions, softmax and cache in FP32 initially. Packed weights require a new storage version, explicit scale/zero-point conventions, safe accumulation and numeric comparisons. Hypothetical fourfold raw projection compression excludes scale and alignment costs. No quantized accuracy or latency benefit is claimed.

## Risks and next-stage inputs

The synthetic dataset is too small and template-heavy to predict language or coding ability. Head sharing trades capacity distribution for cache size. Generic K/V repetition and full-prefix recomputation currently limit CPU savings. Byte tokenization lengthens multilingual prompts. Import/tracing costs dominate cold execution and target-device RAM is unmeasured.

Stage B requires separate authorization. Start with Micro, this frozen tokenizer, FP32 CPU, the selected GQA equations and seed-controlled generated records. Reserve untouched examples before training. A proposed controlled split expands the 1,600 generated integer pairs to 1,120 training, 240 validation and 240 test records, with a new explicit split version. No private memories or pretrained weights are inputs. Run at most 200 updates, batch 8, two intra-op threads and one inter-op thread, with a 10-minute training budget and live memory admission. Stop on non-finite gradients or budget breach.

Accept Stage B's engineering experiment only if weights update, training loss improves, held-out loss/field metrics are published, checkpoint reload matches logits, interrupted resume matches an uninterrupted control, and inference/cancellation/authorization regressions pass. Open the test split only after freezing configuration. A general language training stage additionally requires a licensed, approved corpus manifest and independent language evaluation. Stage A does not authorize either training run.
