# SHALINI Brain V1 — Transformer Engine Design & Research

## 1. Architectural Specification

The research transformer implemented in `brain/transformer/` is an experimental decoder-only causal language model built in TensorFlow and Keras.

### Key Components:
- **RMSNorm (Root Mean Square Normalization):** Pre-layer normalization with trainable scale vectors and numerical epsilon stabilization ($10^{-6}$).
- **Grouped-Query Attention (GQA):** Configurable ratio between query heads ($N_q$) and key/value heads ($N_{kv}$) to reduce KV-cache memory consumption on CPUs.
- **Causal Masking:** Lower-triangular band-part masking to prevent attending to future tokens.
- **SwiGLU Activation:** Gated linear unit feed-forward network ($\text{SwiGLU}(x) = (xW_1 \odot \text{SiLU}(xW_2))W_3$).
- **ByteTokenizer:** Deterministic UTF-8 byte-level tokenization supporting arbitrary character sequences without external vocab dependencies.

---

## 2. Tiny Model Configuration (`TINY_TEST_CONFIG`)

Designed specifically for unit testing and local training verification on low-memory CPU systems:
- Vocabulary Size: 256
- Max Context Length: 64 tokens
- Hidden Dimension: 32
- Intermediate FFN Dimension: 64
- Number of Layers: 1
- Number of Query Heads: 2
- Number of KV Heads: 1 (GQA factor = 2)

---

## 3. Training & Gradient Flow Verification

`train.py` implements `run_tiny_training_experiment()` which executes a multi-step backpropagation loop using `tf.GradientTape` and Adam optimizer.
- Gradients computed across all trainable weights.
- Loss verified to decrease monotonically on synthetic prediction sequences.
- Zero OOM errors on CPU.
