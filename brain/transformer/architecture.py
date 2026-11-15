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
        # input_ids: (batch, seq_len)
        x = self.token_embeddings(input_ids)
        for block in self.blocks:
            x = block(x)
        x = self.norm_final(x)
        logits = self.lm_head(x)
        return logits

    def generate_token(self, input_ids, temperature: float = 0.7) -> int:
        logits = self(input_ids)
        next_token_logits = logits[0, -1, :]
        if temperature > 0:
            next_token_logits = next_token_logits / temperature
            token_id = tf.random.categorical(tf.expand_dims(next_token_logits, 0), num_samples=1)[0, 0]
        else:
            token_id = tf.argmax(next_token_logits, axis=-1)
        return int(token_id.numpy())
