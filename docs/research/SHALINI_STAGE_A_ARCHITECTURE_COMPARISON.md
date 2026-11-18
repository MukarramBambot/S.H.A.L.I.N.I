# Stage A architecture comparison

The design families below are established research. SHALINI owns the local implementation, tokenizer, experiments and trained artifacts. Its contributions in this stage are a controlled parameter-matched comparison, Windows CPU measurements and an explicit runtime contract.

## Candidate families

| Family | Design and sequential state | CPU and training considerations | Stage A disposition |
| --- | --- | --- | --- |
| Efficient multi-head decoder | Each query head has its own K/V. Causal softmax attention, pre-RMSNorm and SwiGLU. A cached step would retain two `N×d` tensors per block. | Dense matmuls and softmax work on CPU. Prefill attention is quadratic in length. Full-prefix decoding repeats work. | Executable MHA control. |
| Grouped-query or multi-query decoder | Several query heads share each K/V head. MQA is the one-KV-head endpoint. A cache retains two `N×(Kd/H)` tensors per block. | Smaller projected K/V and cache. Quality and actual speed depend on kernels and training. The existing implementation repeats K/V in the attention computation, so storage savings alone do not predict its measured runtime. | Executable GQA candidate, four query and two KV heads. MQA is evaluated analytically. |
| Recurrent-attention hybrid | Alternate input-gated diagonal recurrence with causal attention. Recurrence retains one width-`d` state; attention still requires bounded context/cache. | A recurrence has serial dependencies. Parallel training needs a scan, and a generic CPU scan can cost more than small matmuls. Hybrid does not remove the remaining attention layer's quadratic prefill. | Executable hybrid candidate with a recurrent first block and GQA second block. |
| State-space-inspired model | A selective state update can use `h_t=A(x_t)h_{t-1}+B(x_t)u_t`, with readout `y_t=C(x_t)h_t`. | Linear sequence complexity is possible with efficient scan kernels, but selective recurrence training and custom kernel maintenance have a real cost. Finite state can limit exact retrieval of distant information. | Research reviewed. A full selective SSM was deferred. The hybrid recurrence is a simple diagonal gated state experiment. |

The decoder control inherits multi-head attention and causal sequence modeling. GQA provides a defined interpolation between MHA and MQA. Our measurements train from random initialization and do not apply upstream checkpoint conversion. [Transformer paper](https://arxiv.org/abs/1706.03762), [GQA paper](https://arxiv.org/abs/2305.13245v3)

The hybrid research is motivated by recurrent-attention combinations. The implemented update is a simple convex gated state recurrence. It omits Griffin's full recurrent design, local-attention recipe and reported training regime. No Griffin source or pretrained weights were imported. [Griffin paper](https://arxiv.org/abs/2402.19427v1)

Selective SSMs make state transitions input-dependent and emphasize implementation-aware sequence scans. The Stage A prototype does not implement Mamba's selective scan or optimized runtime. Claims about its CPU performance require a separate prototype and benchmark. [Mamba paper](https://arxiv.org/abs/2312.00752v2)

The inherited normalization scales the root-mean-square activation. Rotary positions rotate paired query/key coordinates. The FFN multiplies a linear projection by a SiLU-gated projection. These components are reused from T1. [RMSNorm paper](https://arxiv.org/abs/1910.07467), [RoFormer paper](https://arxiv.org/abs/2104.09864), [GLU variants paper](https://arxiv.org/abs/2002.05202)

## Matched prototypes

All models have two blocks, width 48, a 258-ID byte vocabulary, a 256-position research ceiling, untied input/output embeddings and no bias or padding. MHA has FFN width 96. GQA and hybrid have width 112 to spend their saved attention parameters on the FFN. The hybrid's three square recurrence projections consume the same parameters as the selected GQA projection group. Each model therefore has **71,088 parameters**. This comparison controls total parameter budget, not the exact distribution of capacity across sublayers.

CPU primitive requirements are matmul, elementwise arithmetic, RMSNorm reductions, RoPE and softmax. Hybrid additionally requires a recurrent scan in training and explicit state management for incremental inference. A future independent native backend can implement these operators without any external model file format. Stage A executes through TensorFlow CPU. Cached decoding and native C++ kernels remain future work.
