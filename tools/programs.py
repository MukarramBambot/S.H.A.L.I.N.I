"""Opt-in, fixed Windows hostname probe. No model-controlled commands or options."""
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import ctypes
import json
import re
import socket
import subprocess

from brain.contracts import ContractError
from tools.strict_write import _writer, WriteContext, prepare_request, WriteRejected


@dataclass(frozen=True)
class HostnameProgram:
    # Explicit trusted deployment pin; never learned from a request or auto-approved.
    sha256: str

    def __post_init__(self):
        if type(self.sha256) is not str or not re.fullmatch('[0-9a-f]{64}', self.sha256):
            raise ContractError('program_identity_invalid')


def executable():
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    get = kernel.GetSystemDirectoryW
    get.argtypes = (ctypes.c_wchar_p, ctypes.c_uint)
    get.restype = ctypes.c_uint
    buffer = ctypes.create_unicode_buffer(512)
    length = get(buffer, len(buffer))
    if not 0 < length < len(buffer):
        raise ContractError('program_identity_invalid')
    return Path(buffer.value) / 'hostname.exe'


@contextmanager
def pinned_program(expected):
    writer = _writer(); target = executable()
    with writer._pin(target.parent) as ancestors:
        path = ancestors[0] + str(target)[len(target.anchor):]
        handle = writer._handle(writer.open(path, 0x80000000, 1, None, 3, 0x00200000, None))
        try:
            # System binaries may have WinSxS hard links; deny-write sharing locks
            # the underlying file through every name for the duration of launch.
            writer._metadata(handle, path, allow_links=True)
            if sha256(writer._bytes(handle)).hexdigest() != expected:
                raise ContractError('program_identity_invalid')
            # CreateProcess rejects volume-GUID executable names (WinError 87).
            # Validate the DOS spelling against the same locked file handle.
            writer._metadata(handle, str(target), allow_links=True)
            yield str(target), str(target.parent.parent)
        finally:
            writer.close(handle)


def hostname_worker(data, stop):
    """Runs only within the existing assigned Job Object and bounded IPC worker."""
    try:
        if (set(data) != {'operation','digest','cwd','observed'} or data['operation'] != 'hostname'
                or type(data['cwd']) is not str or len(data['cwd']) > 240):
            raise ContractError('invalid_worker_request')
        policy = HostnameProgram(data['digest']); directory = Path(data['cwd'])
        with _writer()._pin(directory) as observed, pinned_program(policy.sha256) as (image, systemroot):
            if json.loads(json.dumps(observed)) != data['observed']:
                raise ContractError('stale_target')
            if stop.is_set(): return {'error':'program_failed'}
            cwd = observed[0] + str(directory)[len(directory.anchor):]
            with subprocess.Popen([image], executable=image, shell=False, cwd=cwd,
                    env={'SystemRoot':systemroot,'WINDIR':systemroot}, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, close_fds=True,
                    creationflags=subprocess.CREATE_NO_WINDOW) as process:
                output = process.stdout.read(4097)
                if len(output)>4096:
                    # Owner deadline still bounds the worker if exit/wait stalls.
                    process.kill()
                    return {'error':'output_limit'}
                code = process.wait()
            if code != 0: return {'error':'program_failed'}
            text = output.decode('ascii').strip()
            if not text or len(text)>255: return {'error':'output_limit'}
            return {'text':text}
    except ContractError as exc:
        return {'error':exc.code}
    except WriteRejected:
        return {'error':'program_identity_invalid'}
    except (OSError, UnicodeError):
        return {'error':'program_failed'}


def execute_hostname(core, request, policy, policy_current):
    """Same admission, consent and journal as existing capabilities; no new authority."""
    from brain.request_events import report_stage, report_committed, bind_operation, operation_matches, clear_operation
    from brain.worker_supervisor import supervisor
    permission=core.permissions;root=permission.root;confirm=permission.confirm
    if not callable(confirm):raise ContractError('authorization_required')
    expires=min(request.deadline,core.clock.now()+60)
    def check():
        core._check(request);core.model._check(request)
        if (permission.root!=root or permission.confirm is not confirm or not policy_current()
                or core.clock.now()>=expires):
            raise ContractError('authorization_required')
    check()
    context=WriteContext(root,request.metadata.request_id,request.metadata.user_id,
                         request.cancellation.event,permission.scope_current)
    try:
        cwd=prepare_request({'path':'hostname-probe-anchor','content':''},context).target.parent
        observed=_writer().directory_snapshot(cwd)
        with pinned_program(policy.sha256):pass
    except (OSError,WriteRejected) as exc:
        raise ContractError('program_identity_invalid') from exc
    binding={'tool':'run_approved_program','program':'hostname','version':'shalini.tools/1',
             'digest':policy.sha256,'cwd':str(cwd),'directory_identity':observed,
             'request':request.metadata.request_id,'session':request.metadata.session_id,
             'project':request.metadata.project_id,'user':request.metadata.user_id,
             'deadline':request.deadline,'approval_expires':expires,'executable':str(executable()),
             'arguments':[],'environment':'SystemRoot/WINDIR only','stdin':'null','output_limit':4096}
    fingerprint=bind_operation('run_approved_program',binding)
    try:
        report_stage('AWAITING_CONSENT')
        if confirm('run_approved_program',{**binding,'fingerprint':fingerprint},request.metadata.user_id) is not True:
            raise ContractError('approval_denied')
        if not operation_matches('run_approved_program', fingerprint):
            raise ContractError('approval_mismatch')
        check();report_stage('EXECUTING')
        text=supervisor.hostname({'operation':'hostname','digest':policy.sha256,'cwd':str(cwd),
                                 'observed':observed},request.metadata.request_id,check,
                                lambda:min(request.remaining(core.clock),expires-core.clock.now()))
        check()
        if text.casefold()!=socket.gethostname().casefold():raise ContractError('program_verification_failed')
        if report_committed():raise ContractError('commit_outcome_unknown')
        return {'program':'hostname','hostname':text,'process':'completed','worker':'settled',
                'verification':'local_hostname_api','external_effect':'none','fingerprint':fingerprint}
    finally:
        clear_operation()
