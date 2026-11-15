"""SHALINI Brain V1 — Transformer package."""
from .config import TransformerConfig, TINY_TEST_CONFIG
from .attention import RMSNorm, GroupedQueryAttention
from .feedforward import SwiGLUFeedForward
from .architecture import TransformerBlock, ShaliniTransformerModel
from .train import ByteTokenizer, run_tiny_training_experiment

__all__ = [
    "TransformerConfig",
    "TINY_TEST_CONFIG",
    "RMSNorm",
    "GroupedQueryAttention",
    "SwiGLUFeedForward",
    "TransformerBlock",
    "ShaliniTransformerModel",
    "ByteTokenizer",
    "run_tiny_training_experiment",
]
