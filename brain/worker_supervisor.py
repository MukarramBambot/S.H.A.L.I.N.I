"""Disposable read/probe workers. No scheduler, authority, model or replay service.

Only trusted Python supplies an entry point. IPC selects a closed read/probe operation,
never a callable/module/command. Windows jobs contain and reap descendants.
"""
import atexit
import json
import multiprocessing as mp
import os
import math
from dataclasses import dataclass, field
from threading import BoundedSemaphore, Lock, Event
from time import monotonic, sleep

from .contracts.api import ContractError

MAX_IPC = 16384


from .inference.windows_job import KillOnCloseJob


class WindowsJob(KillOnCloseJob):
    def __init__(self):
        if os.name != 'nt':
            raise ContractError('worker_platform_unsupported')
        super().__init__(process_memory=256 * 1024**2, job_memory=384 * 1024**2, active_limit=4)

    def assign(self, process):
        self.assign_handle(process.sentinel)


def _gated_worker(entry, channel, stop, release, deadline):
    """Trusted bootstrap only; reviewed entry runs after assignment, never before."""
    try:
        with open(os.devnull, 'r+b', buffering=0) as null:
            for descriptor in (0, 1, 2):
                os.dup2(null.fileno(), descriptor)
        while not release.wait(.01):
            if stop.is_set() or monotonic() >= deadline:
                return
        if not stop.is_set() and monotonic() < deadline:
            entry(channel, stop)
    finally:
        channel.close()


def _read_worker(channel, stop):
    """Startup handshake precedes all operation IPC and file access."""
    try:
        channel.send_bytes(b'READY/1')
        payload = channel.recv_bytes(MAX_IPC)
        data = json.loads(payload)
        if type(data) is dict and data.get('operation') == 'hostname':
            from tools.programs import hostname_worker
            response = hostname_worker(data, stop)
            channel.send_bytes(json.dumps(response).encode('utf-8'))
            return
        if (type(data) is not dict or set(data) != {'operation', 'path'}
                or data['operation'] != 'read_text_file'
                or type(data['path']) is not str or len(data['path']) > 4096):
            channel.send_bytes(b'{"error":"invalid_worker_request"}'); return
        if stop.is_set():
            return
        try:
            with open(data['path'], 'r', encoding='utf-8', errors='replace') as stream:
                value = stream.read(2000)
            response = {'text': value}
        except OSError:
            response = {'error': 'read_transport_failure'}
        encoded = json.dumps(response, ensure_ascii=False).encode('utf-8')
        if len(encoded) > MAX_IPC:
            channel.send_bytes(b'{"error":"ipc_failure"}')
        elif not stop.is_set():
            channel.send_bytes(encoded)
    finally:
        channel.close()


@dataclass
class _Owned:
    request_id: str
    process: object
    channel: object
    stop: object
    job: object
    cleanup_lock: Lock = field(default_factory=Lock)
    assigned: bool = False
    cleaned: bool = False
    process_closed: bool = False
    servicing: bool = True
    phase: str = 'reserved'
    child_channel: object = None
    cleanup_diagnostic: tuple = ()  # stage, elapsed seconds, safe native error number


class ReadWorkerSupervisor:
    """Two owned disposable operations, no queue or replacement of unsettled work."""
    def __init__(self, *, _entry=_read_worker):
        self.context = mp.get_context('spawn')
        self.entry = _entry  # Trusted constructor test seam, never from IPC/model.
        self.slots = BoundedSemaphore(2)
        self.lock = Lock()
        self.owned = {}
        self.closing = False

    @staticmethod
    def _receive(owner, check, deadline):
        while True:
            check()
            if owner.stop.is_set():
                raise ContractError('cancelled')
            if monotonic() >= deadline:
                raise ContractError('worker_unresponsive')
            if owner.channel.poll(.01):
                try:
                    return owner.channel.recv_bytes(MAX_IPC)
                except EOFError:
                    owner.process.join(.05)
                    if monotonic() >= deadline:
                        raise ContractError('worker_unresponsive') from None
                    code = 'worker_crashed' if owner.process.exitcode else 'ipc_failure'
                    raise ContractError(code) from None
                except OSError:
                    raise ContractError('ipc_failure') from None
            if not owner.process.is_alive():
                raise ContractError('worker_crashed')

    def read(self, path, request_id, check, remaining):
        if type(path) is not str or len(path) > 4096 or '\x00' in path:
            raise ContractError('invalid_worker_request')
        return self._exchange({'operation': 'read_text_file', 'path': path}, request_id, check, remaining)

    def hostname(self, payload, request_id, check, remaining):
        # Trusted adapter only. Child independently validates the closed schema.
        return self._exchange(payload, request_id, check, remaining)

    def _exchange(self, data, request_id, check, remaining):
        check()
        seconds = remaining()
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or not 0 < seconds <= 300:
            raise ContractError('invalid_worker_request')
        deadline = monotonic() + seconds
        admitted_check = check
        def check():
            admitted_check()
            if monotonic() >= deadline:
                raise ContractError('deadline_exceeded')
        payload = json.dumps(data).encode('utf-8')
        if len(payload) > MAX_IPC:
            raise ContractError('invalid_worker_request')
        if not self.slots.acquire(blocking=False):
            raise ContractError('worker_capacity')
        owner = None; child = None; job = None; parent = None
        try:
            owner = _Owned(request_id, None, None, Event(), None)
            with self.lock:
                if self.closing:
                    raise ContractError('shutdown_incomplete')
                if request_id in self.owned:
                    raise ContractError('busy')
                self.owned[request_id] = owner
            try:
                job = owner.job = WindowsJob()
                parent, child = self.context.Pipe(duplex=True)
                owner.channel = parent
                owner.child_channel = child
                stop = self.context.Event()
                with self.lock:
                    if owner.stop.is_set(): stop.set()
                    owner.stop = stop
                release = self.context.Event()
                process = owner.process = self.context.Process(target=_gated_worker,
                    args=(self.entry, child, stop, release, deadline), daemon=True)
            except ContractError:
                raise
            except Exception:
                raise ContractError('worker_start_failed') from None
            # Overall deadline includes startup; no fallback resets it.
            check()
            try:
                owner.phase = 'starting'
                process.start()
                child.close(); child = None; owner.child_channel = None
                job.assign(process); owner.assigned = True
                owner.phase = 'contained'
            except Exception:
                raise ContractError('worker_start_failed') from None
            check()
            if stop.is_set() or monotonic() >= deadline:
                raise ContractError('cancelled' if stop.is_set() else 'deadline_exceeded')
            release.set()
            if self._receive(owner, check, min(deadline, monotonic() + 5)) != b'READY/1':
                raise ContractError('ipc_failure')
            check()
            if stop.is_set():
                raise ContractError('cancelled')
            parent.send_bytes(payload)
            owner.phase = 'executing'
            response = json.loads(self._receive(owner, check, deadline))
            check()
            if (type(response) is not dict or len(response) != 1
                    or not (set(response) == {'text'} and type(response['text']) is str
                            and len(response['text']) <= 2000
                            or set(response) == {'error'} and response['error'] in
                            ('invalid_worker_request', 'read_transport_failure', 'ipc_failure',
                             'program_identity_invalid', 'program_failed', 'output_limit', 'stale_target'))):
                raise ContractError('ipc_failure')
            if 'error' in response:
                raise ContractError(response['error'])
            return response['text']
        except (ValueError, TypeError, OSError, EOFError):
            raise ContractError('ipc_failure') from None
        finally:
            if owner is None:
                if child is not None: child.close()
                if parent is not None: parent.close()
                if job is not None: job.close()
                self.slots.release()
            else:
                try:
                    if not self._cleanup(owner):
                        raise ContractError('shutdown_incomplete') from None
                finally:
                    owner.servicing = False

    def _cleanup(self, owner):
        if not owner.cleanup_lock.acquire(blocking=False):
            return False
        started = monotonic()
        stage = "begin"
        native_error = None
        try:
            if owner.cleaned: return True
            owner.phase = 'cancelling'
            stage = "signal"
            owner.stop.set()
            p = owner.process
            if p is not None and not owner.process_closed and p.pid is not None:
                stage = "initial_join"
                p.join(.05)
                # Kill the job even if the parent already exited: descendants may remain.
                if owner.assigned:
                    stage = "member_handles"
                    handles = owner.job.member_handles()
                    try:
                        stage = "terminate_job"
                        owner.job.terminate()
                    except BaseException:
                        owner.job.wait_members(handles, 0)
                        raise
                    stage = "wait_members"
                    if not owner.job.wait_members(handles): return False
                elif p.is_alive():
                    p.terminate()  # Before READY release; no reviewed operation started.
                stage = "parent_join"
                p.join(.5)
                stage = "active_members"
                until = monotonic() + .5
                while owner.assigned and owner.job.active() and monotonic() < until:
                    sleep(.01)
                if p.is_alive() or owner.assigned and owner.job.active(): return False
                stage = "close_process"
                p.close()
                owner.process_closed = True
            stage = "close_handles"
            if owner.child_channel is not None:
                owner.child_channel.close()
                owner.child_channel = None
            if owner.channel is not None: owner.channel.close()
            if owner.job is not None: owner.job.close()
            owner.cleaned = True
            with self.lock:
                if self.owned.get(owner.request_id) is owner:
                    self.owned.pop(owner.request_id)
            self.slots.release()
            owner.phase = 'settled'
            stage = "complete"
            return True
        except Exception as exc:
            value = getattr(exc, "winerror", None)
            native_error = value if type(value) is int else None
            return False  # Retained in owned; caller gets SHUTDOWN_INCOMPLETE.
        finally:
            if not owner.cleaned:
                owner.phase = 'unsettled'
            owner.cleanup_diagnostic = (stage, monotonic() - started, native_error)
            owner.cleanup_lock.release()

    def reconcile(self, request_id):
        """Retry only cleanup of a retained owner; never replay an operation or PID."""
        with self.lock:
            owner = self.owned.get(request_id)
        if owner is None:
            return True
        if owner.servicing:
            return False
        return self._cleanup(owner)

    def shutdown(self, timeout=.25):
        with self.lock:
            self.closing = True
            owners = tuple(self.owned.values())
            for owner in owners: owner.stop.set()
        until = monotonic() + max(0, timeout)
        while monotonic() < until:
            with self.lock:
                if not self.owned: break
            sleep(.01)
        with self.lock:
            return tuple(self.owned)


supervisor = ReadWorkerSupervisor()
atexit.register(supervisor.shutdown)
