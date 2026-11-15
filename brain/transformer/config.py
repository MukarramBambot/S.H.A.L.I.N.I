"""SHALINI Brain V1 — Transformer Architecture Configuration.
Decoder-only causal transformer specification with support for GQA, SwiGLU, and RoPE.
"""

from dataclasses import dataclass


@dataclass
class TransformerConfig:
    vocab_size: int = 1000
    max_context_length: int = 128
    hidden_dim: int = 64
    intermediate_dim: int = 128
    num_layers: int = 2
    num_heads: int = 4
    num_kv_heads: int = 2  # Grouped Query Attention (GQA)
    eps: float = 1e-5
    dropout_rate: float = 0.0


TINY_TEST_CONFIG = TransformerConfig(
    vocab_size=256,
    max_context_length=64,
    hidden_dim=32,
    intermediate_dim=64,
    num_layers=1,
    num_heads=2,
    num_kv_heads=1,
)
