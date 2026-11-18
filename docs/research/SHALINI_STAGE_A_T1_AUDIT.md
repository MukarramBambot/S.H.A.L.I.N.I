# Stage A T1 audit

Audit baseline `c27483513bc3d88690811ef6b4e29c9bf726dd54`. Stage A is isolated research. Brain V3.1 Phase 07 remains target-pending and Phase 08 remains unstarted.

## Inspected implementation

- `brain/transformer/architecture.py`, `attention.py`, `feedforward.py` and `config.py` implement the custom Keras decoder. The locally trained T1 checkpoints have 25,824 parameters, vocabulary 258, hidden width 32, FFN width 64, one block, two query heads, one KV head and 1,024 positions. Embeddings and output projection are untied.
- Attention applies RoPE to adjacent even/odd query and key coordinates, repeats grouped key/value heads for the queries, scales by the inverse square root of head width and masks future positions before softmax. RMSNorm and SwiGLU are existing SHALINI implementations using TensorFlow operators. The production attention accepts a mask argument but only implements causal masking. Padding is outside its supported contract.
- `tokenizer.py` maps exact UTF-8 bytes to IDs 0–255, BOS to 256 and EOS to 257. Encode/decode is lossless for valid UTF-8, with control IDs omitted by decode. Incremental generation separately replaces invalid UTF-8 or unsafe display control bytes. No unknown token or pad token exists.
- `experiment.py` trains on generated cycles with explicit Adam state, clipping and a step-driven decay schedule. The old reference's longer validation strings share its training cycle. The newer disjoint-cycle checkpoint trains on four ordered cycles and validates on different permutations. Neither dataset establishes language competence. Private memories and conversations are excluded.
- V2 checkpoints use bounded JSON and uncompressed numeric NPZ archives. The loader checks dimensions, counts, digests, dtypes, shapes, sizes and finite values, with pickle disabled by its array reader. It rebuilds the known model from local code. V1 HDF5 compatibility is restricted to pinned local artifacts. Checkpoint hashes detect changes without authenticating a publisher.
- `brain/inference/shalini_t1_backend.py` loads local weights, performs autoregressive token generation, enforces actual byte counts plus BOS/separators/output reserve, and cooperatively checks cancellation. The optional dynamic TensorFlow graph optimizes the full-prefix computation. There is no implemented T1 KV cache.
- `brain/core.py` and `brain/application.py` connect T1 through the shared scoped memory, strict authorization, lifecycle journal and text surfaces. Model output carries no write authority. The inference path is TensorFlow CPU and requires no external pretrained engine. Existing reference backends remain isolated historical/regression paths.

## Prior evidence and fresh checks

The inspected tests cover numerical attention, RoPE, causal prefixes, gradients, checkpoint corruption, deterministic generation, seeded sampling and resumed training. Phase 07 measured substantial warm graph improvements and variable cold import latency on the Core 5 host. The historical five-item capability suite scored T1 0/5. Those scores remain historical capability evidence. Stage A remeasures initialization, loss, generation and resources independently and reruns the regression suite. See the [experiment record](SHALINI_STAGE_A_EXPERIMENTS.md).

Parameter calculation for the observed T1 is

`2Vd + L[(2+2K/H)d² + 3df + 2d] + d`

with `V=258, d=32, L=1, H=2, K=1, f=64`, yielding `16,512 + 3,072 + 6,144 + 64 + 32 = 25,824`.

TensorFlow, Keras, NumPy and Python are the numerical/runtime dependencies. CUDA is unnecessary. Stage A preserves all original model files. The target i3-1215U with 8 GB has not been tested.
