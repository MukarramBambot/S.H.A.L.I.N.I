"""SHALINI Brain V1 — Attention Components in TensorFlow / Keras.
Features Rotary Positional Embeddings (RoPE), RMSNorm, and Grouped-Query Attention (GQA).
"""

import tensorflow as tf
from tensorflow import keras
from .config import TransformerConfig


class RMSNorm(keras.layers.Layer):
    """Root Mean Square Layer Normalization."""

    def __init__(self, dim: int, eps: float = 1e-6, **kwargs):
        super().__init__(**kwargs)
        self.eps = eps
        self.dim = dim

    def build(self, input_shape):
        self.scale = self.add_weight(
            name="scale",
            shape=(self.dim,),
            initializer="ones",
            trainable=True,
        )
        super().build(input_shape)

    def call(self, x):
        variance = tf.reduce_mean(tf.square(x), axis=-1, keepdims=True)
        return x * tf.math.rsqrt(variance + self.eps) * self.scale


class GroupedQueryAttention(keras.layers.Layer):
    """Causal Multi-Head / Grouped-Query Attention with Rotary Embeddings."""

    def __init__(self, config: TransformerConfig, **kwargs):
        super().__init__(**kwargs)
        self.config = config
        self.hidden_dim = config.hidden_dim
        self.num_heads = config.num_heads
        self.num_kv_heads = config.num_kv_heads
        self.head_dim = self.hidden_dim // self.num_heads
        if (self.hidden_dim % self.num_heads or self.num_heads % self.num_kv_heads
                or self.head_dim % 2):
            raise ValueError("Attention requires divisible head counts and an even head dimension.")
        self.num_queries_per_kv = self.num_heads // self.num_kv_heads

        self.q_proj = keras.layers.Dense(self.num_heads * self.head_dim, use_bias=False)
        self.k_proj = keras.layers.Dense(self.num_kv_heads * self.head_dim, use_bias=False)
        self.v_proj = keras.layers.Dense(self.num_kv_heads * self.head_dim, use_bias=False)
        self.out_proj = keras.layers.Dense(self.hidden_dim, use_bias=False)

    def _rotate(self, x, seq_len):
        indices = tf.cast(tf.range(0, self.head_dim, 2), tf.float32)
        frequencies = tf.pow(10000.0, -indices / self.head_dim)
        angles = tf.cast(tf.range(seq_len), tf.float32)[:, None] * frequencies[None, :]
        cosine, sine = tf.cast(tf.cos(angles), x.dtype), tf.cast(tf.sin(angles), x.dtype)
        even, odd = x[..., ::2], x[..., 1::2]
        return tf.reshape(tf.stack((even * cosine - odd * sine, even * sine + odd * cosine), axis=-1), tf.shape(x))

    def call(self, x, mask=None):
        batch_size = tf.shape(x)[0]
        seq_len = tf.shape(x)[1]

        q = self.q_proj(x)
        k = self.k_proj(x)
        v = self.v_proj(x)

        # Reshape to (batch, seq_len, num_heads, head_dim)
        q = tf.reshape(q, (batch_size, seq_len, self.num_heads, self.head_dim))
        k = tf.reshape(k, (batch_size, seq_len, self.num_kv_heads, self.head_dim))
        v = tf.reshape(v, (batch_size, seq_len, self.num_kv_heads, self.head_dim))

        # Transpose to (batch, num_heads, seq_len, head_dim)
        q = tf.transpose(q, (0, 2, 1, 3))
        k = tf.transpose(k, (0, 2, 1, 3))
        v = tf.transpose(v, (0, 2, 1, 3))
        q, k = self._rotate(q, seq_len), self._rotate(k, seq_len)

        # If GQA, repeat k and v across queries per kv head
        if self.num_queries_per_kv > 1:
            k = tf.repeat(k, repeats=self.num_queries_per_kv, axis=1)
            v = tf.repeat(v, repeats=self.num_queries_per_kv, axis=1)

        # Scaled dot-product attention
        scale = tf.math.rsqrt(tf.cast(self.head_dim, tf.float32))
        scores = tf.matmul(tf.cast(q, tf.float32), tf.cast(k, tf.float32), transpose_b=True) * scale

        # Apply causal mask (lower triangular)
        causal_mask = tf.linalg.band_part(tf.ones((seq_len, seq_len), dtype=tf.bool), -1, 0)
        causal_mask = tf.reshape(causal_mask, (1, 1, seq_len, seq_len))
        scores = tf.where(causal_mask, scores, -1e9)

        probs = tf.nn.softmax(scores, axis=-1)
        context = tf.matmul(tf.cast(probs, v.dtype), v)

        # Transpose back and project
        context = tf.transpose(context, (0, 2, 1, 3))
        context = tf.reshape(context, (batch_size, seq_len, self.hidden_dim))
        return self.out_proj(context)
