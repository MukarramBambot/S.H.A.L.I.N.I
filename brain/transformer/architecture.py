"""SHALINI Brain V1 — Decoder-Only Causal Transformer Language Model in TensorFlow/Keras."""

import tensorflow as tf
from tensorflow import keras
from .config import TransformerConfig
from .attention import RMSNorm, GroupedQueryAttention
from .feedforward import SwiGLUFeedForward


class TransformerBlock(keras.layers.Layer):
    """Transformer decoder block with Pre-RMSNorm and Residual connections."""

    def __init__(self, config: TransformerConfig, **kwargs):
        super().__init__(**kwargs)
        self.norm1 = RMSNorm(config.hidden_dim, eps=config.eps)
        self.attn = GroupedQueryAttention(config)
        self.norm2 = RMSNorm(config.hidden_dim, eps=config.eps)
        self.ffn = SwiGLUFeedForward(config)

    def call(self, x, mask=None):
        h = x + self.attn(self.norm1(x), mask=mask)
        out = h + self.ffn(self.norm2(h))
        return out


class ShaliniTransformerModel(keras.Model):
    """Autoregressive Causal Language Model."""

    def __init__(self, config: TransformerConfig, **kwargs):
        super().__init__(**kwargs)
        self.config = config
        self.token_embeddings = keras.layers.Embedding(config.vocab_size, config.hidden_dim)
        self.blocks = [TransformerBlock(config) for _ in range(config.num_layers)]
        self.norm_final = RMSNorm(config.hidden_dim, eps=config.eps)
        self.lm_head = keras.layers.Dense(config.vocab_size, use_bias=False)

    def call(self, input_ids):
        tf.debugging.assert_rank(input_ids, 2)
        if not input_ids.dtype.is_integer:
            raise ValueError("T1 input IDs must be integers.")
        tf.debugging.assert_positive(tf.shape(input_ids))
        tf.debugging.assert_less_equal(tf.shape(input_ids)[1], self.config.max_context_length)
        input_ids = tf.cast(input_ids, tf.int64)
        tf.debugging.assert_greater_equal(input_ids, tf.constant(0, tf.int64))
        tf.debugging.assert_less(input_ids, tf.constant(self.config.vocab_size, tf.int64))
        x = self.token_embeddings(input_ids)
        for block in self.blocks:
            x = block(x)
        x = self.norm_final(x)
        logits = self.lm_head(x)
        return logits

    def next_logits(self, input_ids):
        logits = self(input_ids)[0, -1, :]
        return tf.debugging.check_numerics(logits, "Non-finite T1 generation logits.")

    def generate_token(self, input_ids, temperature: float = 0.7, seed=None, decoder=None) -> int:
        next_token_logits = (decoder or self.next_logits)(input_ids)
        if temperature > 0:
            next_token_logits = next_token_logits / temperature
            scores = tf.expand_dims(next_token_logits, 0)
            samples = (tf.random.categorical(scores, num_samples=1) if seed is None
                       else tf.random.stateless_categorical(scores, num_samples=1, seed=seed))
            token_id = samples[0, 0]
        else:
            token_id = tf.argmax(next_token_logits, axis=-1)
        return int(token_id.numpy())
