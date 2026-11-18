"""Small matched CPU research models built from SHALINI's own neural layers."""

from dataclasses import dataclass

import tensorflow as tf
from tensorflow import keras

from ..transformer.architecture import TransformerBlock
from ..transformer.attention import RMSNorm
from ..transformer.config import TransformerConfig
from ..transformer.feedforward import SwiGLUFeedForward
from ..transformer.tokenizer import T1Tokenizer


def decoder_parameter_count(config):
    """Untied embeddings, bias-free attention/FFN and pre/final RMSNorm."""
    width = config.hidden_dim
    attention = 2*width*width + 2*width*width*config.num_kv_heads//config.num_heads
    block = attention + 3*width*config.intermediate_dim + 2*width
    return 2*config.vocab_size*width + config.num_layers*block + width


@dataclass(frozen=True)
class CandidateConfig:
    family: str
    hidden_dim: int = 48
    context: int = 256

    def transformer(self):
        if self.family not in ("mha", "gqa", "hybrid"):
            raise ValueError("Unknown Stage A architecture.")
        if type(self.hidden_dim) is not int or self.hidden_dim not in (24, 48):
            raise ValueError("Stage A research width must be 24 or 48.")
        if type(self.context) is not int or not 2 <= self.context <= 256:
            raise ValueError("Stage A context must be in [2, 256].")
        width = self.hidden_dim
        return TransformerConfig(
            vocab_size=T1Tokenizer.SIZE, max_context_length=self.context, hidden_dim=width,
            intermediate_dim=2*width if self.family == "mha" else 7*width//3,
            num_layers=2, num_heads=4, num_kv_heads=4 if self.family == "mha" else 2,
        )

    def parameter_count(self):
        return decoder_parameter_count(self.transformer())


class GatedRecurrence(keras.layers.Layer):
    """Input-gated stable diagonal recurrence, with one scalar state per channel."""

    def __init__(self, width, **kwargs):
        super().__init__(**kwargs)
        self.gate = keras.layers.Dense(width, use_bias=False)
        self.value = keras.layers.Dense(width, use_bias=False)
        self.output_projection = keras.layers.Dense(width, use_bias=False)

    def call(self, inputs):
        gates = tf.transpose(tf.sigmoid(self.gate(inputs)), (1, 0, 2))
        values = tf.transpose(tf.tanh(self.value(inputs)), (1, 0, 2))
        def advance(state, item):
            gate, value = item
            return gate*state + (1-gate)*value

        sequence = tf.scan(advance, (gates, values), initializer=tf.zeros_like(values[0]))
        return self.output_projection(tf.transpose(sequence, (1, 0, 2)))


class RecurrentBlock(keras.layers.Layer):
    def __init__(self, config, **kwargs):
        super().__init__(**kwargs)
        self.norm1 = RMSNorm(config.hidden_dim, eps=config.eps)
        self.recurrence = GatedRecurrence(config.hidden_dim)
        self.norm2 = RMSNorm(config.hidden_dim, eps=config.eps)
        self.ffn = SwiGLUFeedForward(config)

    def call(self, inputs):
        hidden = inputs + self.recurrence(self.norm1(inputs))
        return hidden + self.ffn(self.norm2(hidden))


class CandidateModel(keras.Model):
    def __init__(self, specification, **kwargs):
        super().__init__(**kwargs)
        self.specification = specification
        config = specification.transformer()
        self.token_embeddings = keras.layers.Embedding(config.vocab_size, config.hidden_dim)
        first = (RecurrentBlock(config) if specification.family == "hybrid" else TransformerBlock(config))
        self.blocks = [first, TransformerBlock(config)]
        self.norm = RMSNorm(config.hidden_dim, eps=config.eps)
        self.output_projection = keras.layers.Dense(config.vocab_size, use_bias=False)

    def call(self, ids):
        tf.debugging.assert_rank(ids, 2)
        if not ids.dtype.is_integer:
            raise ValueError("Candidate input IDs must be integers.")
        tf.debugging.assert_positive(tf.shape(ids))
        tf.debugging.assert_less_equal(tf.shape(ids)[1], self.specification.context)
        ids = tf.cast(ids, tf.int64)
        tf.debugging.assert_greater_equal(ids, tf.constant(0, tf.int64))
        tf.debugging.assert_less(ids, tf.constant(T1Tokenizer.SIZE, tf.int64))
        hidden = self.token_embeddings(ids)
        for block in self.blocks:
            hidden = block(hidden)
        return self.output_projection(self.norm(hidden))

    def next_logits(self, ids):
        return tf.debugging.check_numerics(self(ids)[0, -1], "Non-finite candidate logits.")
