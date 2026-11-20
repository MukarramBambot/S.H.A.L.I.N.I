"""T1 compatibility adapter; immutable byte snapshots, existing trained-weight loader."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import ctypes as c
from ctypes import wintypes as w
import json
import os
import math
from time import monotonic

from brain.contracts import ContractError
from brain.contracts.model_backend import GenerationChunk, GenerationRequest, require_admission
from brain.inference.interface import ModelConfig
from brain.inference.shalini_t1_backend import T1Backend


def _snapshot(path, limit, check):
    """Reuse audited NTFS ancestor pinning and reparse/hardlink/final-name checks."""
    from tools.windows_write import WindowsWriter, WriteRejected, _READ, _SHARE_READ, _EXISTING, _OPEN_REPARSE
    if os.name != 'nt': raise ContractError('artifact_platform_unsupported')
    try:
        reader = WindowsWriter()
        with reader._pin(path.parent) as ancestors:
            canonical = ancestors[0] + str(path)[len(path.anchor):]
            handle = reader._handle(reader.open(canonical, _READ, _SHARE_READ, None, _EXISTING, _OPEN_REPARSE, None))
            try:
                info = reader._metadata(handle, canonical)
                if (info.size_hi << 32 | info.size_lo) > limit: raise ContractError('model_artifact_invalid')
                chunks = []; size = 0
                while True:
                    check(); buffer = c.create_string_buffer(min(65536, limit + 1 - size)); received = w.DWORD()
                    reader._check(reader.read(handle, buffer, len(buffer), c.byref(received), None))
                    if not received.value: break
                    size += received.value
                    if size > limit: raise ContractError('model_artifact_invalid')
                    chunks.append(buffer.raw[:received.value])
                check(); return b''.join(chunks)
            finally: reader.close(handle)
    except WriteRejected as exc:
        raise ContractError('model_artifact_invalid') from exc
    except OSError as exc:
        code = 'model_artifact_missing' if getattr(exc, 'winerror', 0) in (2, 3) else 'model_artifact_invalid'
        raise ContractError(code) from exc


class T1Adapter:
    def __init__(self, config, clock):
        self.settings, self.clock = config, clock
        self.native = T1Backend()
        self.scratch = None
        self.artifact_validated = False

    def load(self, request, check):
        require_admission(request)
        cfg = self.settings; root = cfg.approved_root
        # Do NOT resolve through a junction before native ancestor pinning.
        directory = root / cfg.artifact
        check()
        manifest_bytes = _snapshot(directory/'manifest.json', 16384, check)
        if sha256(manifest_bytes).hexdigest() != cfg.manifest_sha256:
            raise ContractError('model_artifact_invalid')
        try:
            manifest = json.loads(manifest_bytes)
            if (type(manifest) is not dict or type(manifest['version']) is not int or manifest['version'] not in (1, 2)
                    or type(manifest['parameters']) is not int or not 0 < manifest['parameters'] <= 1_000_000):
                raise ValueError()
            dimensions = manifest['config']
            caps = {'vocab_size':258, 'max_context_length':1024, 'hidden_dim':64, 'intermediate_dim':256,
                    'num_layers':2, 'num_heads':4, 'num_kv_heads':4}
            if (type(dimensions) is not dict or set(dimensions) != set(caps)|{'eps','dropout_rate'}
                    or any(type(dimensions[k]) is not int or not 0 < dimensions[k] <= maximum for k,maximum in caps.items())):
                raise ValueError()
            if (dimensions['vocab_size'] != 258 or dimensions['hidden_dim'] % dimensions['num_heads']
                    or dimensions['num_heads'] % dimensions['num_kv_heads']
                    or cfg.context_tokens > dimensions['max_context_length']): raise ValueError()
            if (type(manifest['steps']) is not int or not 0 < manifest['steps'] <= 1_000_000
                    or type(dimensions['eps']) not in (int,float) or not math.isfinite(dimensions['eps'])
                    or not 0 < dimensions['eps'] <= 1 or type(dimensions['dropout_rate']) not in (int,float)
                    or dimensions['dropout_rate'] != 0): raise ValueError()
            version = manifest['version']
            name = 'model.npz' if version == 2 else 'model.weights.h5'
            if version == 2 and manifest['architecture'] != 't1-decoder-v1': raise ValueError()
            if version == 2 and (type(manifest.get('sha256')) is not dict or type(manifest['sha256'].get(name)) is not str):
                raise ValueError()
        except (ValueError, TypeError, KeyError) as exc:
            raise ContractError('model_artifact_invalid') from exc
        tokenizer = _snapshot(directory/'tokenizer.json', 1024, check)
        try:
            if json.dumps(json.loads(tokenizer),sort_keys=True) != json.dumps(
                    {'type':'utf8-byte','version':1,'size':258,'bos':256,'eos':257},sort_keys=True): raise ValueError()
        except (ValueError, TypeError) as exc: raise ContractError('model_artifact_invalid') from exc
        weights = _snapshot(directory/name, 32*1024**2, check)
        if version == 2 and sha256(weights).hexdigest() != manifest.get('sha256',{}).get(name):
            raise ContractError('model_artifact_invalid')
        check()
        self.scratch = TemporaryDirectory(prefix='shalini-t1-snapshot-')
        staged = Path(self.scratch.name)
        for name_, data in [('manifest.json',manifest_bytes),('tokenizer.json',tokenizer),(name,weights)]:
            (staged/name_).write_bytes(data)
        self.artifact_validated = True
        timeout = min(cfg.load_seconds, request.remaining(self.clock))
        started = monotonic()
        config = ModelConfig('SHALINI-T1', str(staged), temperature=cfg.temperature, max_tokens=cfg.max_output_tokens,
                             context_window=cfg.context_tokens,
                             extra_params={'load_cancelled':request.cancellation.event, 'load_timeout_seconds':timeout,
                                           'n_threads':cfg.threads, 'graph_decode':False})
        try:
            if self.native.load(config) is not True or not self.native.health().get('loaded'):
                raise ContractError('model_load_failed')
            if self.native.health().get('tf_threads') != (cfg.threads,1):
                raise ContractError('resource_limit')
            check()
            if monotonic()-started >= timeout: raise ContractError('generation_timeout')
        except ContractError: raise
        except Exception as exc:
            check(); raise ContractError('model_load_failed') from exc

    def stream(self, generation, request, check):
        require_admission(request)
        if type(generation) is not GenerationRequest or generation.metadata is not request.metadata:
            raise ContractError('invalid_generation_request')
        check()
        messages = [{'role':role, 'content':text} for role,text in generation.messages]
        # Exact tokenizer counts and reserve, with no silent truncation/variant fallback.
        if self.native.count_tokens('\n'.join(x['content'] for x in messages))+1+generation.parameters.output_tokens > generation.context_tokens:
            raise ContractError('context_limit_exceeded')
        options = {'max_tokens':generation.parameters.output_tokens,'temperature':generation.parameters.temperature,
                   'seed':generation.parameters.seed, 'cancelled':request.cancellation.event,
                   'timeout_seconds':min(self.settings.generation_seconds,request.remaining(self.clock)),
                   'check_resources':check}
        if generation.streaming:
            for sequence,text in enumerate(self.native.stream(messages,options)):
                check(); yield GenerationChunk(sequence,text)
        else:
            result = self.native.generate(messages,options)
            check()
            if result.execution_mode != 'RESEARCH_TRANSFORMER' or result.fallback_used:
                raise ContractError('backend_not_allowed')
            yield GenerationChunk(0,result.text,buffered=True)

    def cancel(self): self.native.cancel()

    def close(self):
        if self.native.unload() is not True: raise ContractError('backend_shutdown_incomplete')
        if self.scratch is not None:
            self.scratch.cleanup(); self.scratch = None
