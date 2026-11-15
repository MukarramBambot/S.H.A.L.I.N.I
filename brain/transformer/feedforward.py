"""SHALINI Brain V1 — SwiGLU Feed-Forward Network."""

import tensorflow as tf
from tensorflow import keras
from .config import TransformerConfig


class SwiGLUFeedForward(keras.layers.Layer):
    """Swish-Gated Linear Unit (SwiGLU) Feed-Forward Network."""

    def __init__(self, config: TransformerConfig, **kwargs):
        super().__init__(**kwargs)
        self.w1 = keras.layers.Dense(config.intermediate_dim, use_bias=False)
        self.w2 = keras.layers.Dense(config.intermediate_dim, use_bias=False)
        self.w3 = keras.layers.Dense(config.hidden_dim, use_bias=False)

    def call(self, x):
        # SwiGLU: (xW1 * swish(xW2)) W3
        gate = tf.nn.silu(self.w2(x))
        linear = self.w1(x)
        return self.w3(gate * linear)
