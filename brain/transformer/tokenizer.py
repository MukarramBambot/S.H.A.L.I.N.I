"""A versioned, lossless UTF-8 byte vocabulary for T1 experiments."""

import json


class T1Tokenizer:
    BOS = 256
    EOS = 257
    SIZE = 258
    SPEC = {"type": "utf8-byte", "version": 1, "size": SIZE, "bos": BOS, "eos": EOS}

    def encode(self, text):
        return list(text.encode("utf-8"))

    def decode(self, ids):
        return bytes(token for token in ids if token not in (self.BOS, self.EOS)).decode("utf-8")

    def serialize(self):
        return json.dumps(self.SPEC, sort_keys=True)

    @classmethod
    def restore(cls, payload):
        if json.loads(payload) != cls.SPEC:
            raise ValueError("Unsupported T1 tokenizer manifest.")
        return cls()
