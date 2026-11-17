"""A versioned, lossless UTF-8 byte vocabulary for T1 experiments."""

import json


class T1Tokenizer:
    BOS = 256
    EOS = 257
    SIZE = 258
    SPEC = {"type": "utf8-byte", "version": 1, "size": SIZE, "bos": BOS, "eos": EOS}

    def encode(self, text):
        if not isinstance(text, str):
            raise TypeError("T1 expects Unicode text.")
        return list(text.encode("utf-8"))

    def decode(self, ids):
        result = bytearray()
        for token in ids:
            if type(token) is not int or not 0 <= token < self.SIZE:
                raise ValueError("T1 token ID out of range.")
            if token < self.BOS:
                result.append(token)
        return result.decode("utf-8")

    def serialize(self):
        return json.dumps(self.SPEC, sort_keys=True)

    @classmethod
    def restore(cls, payload):
        if len(payload) > 1024 or cls().serialize() != json.dumps(json.loads(payload), sort_keys=True):
            raise ValueError("Unsupported T1 tokenizer manifest.")
        return cls()
