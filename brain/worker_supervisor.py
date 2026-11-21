"""Disposable read workers. No scheduler, authorization, model or replay service.

Only trusted Python supplies an entry point. IPC selects a closed read operation,
never a callable/module/command. Windows jobs contain and reap descendants.
"""
import atexit
import json
import multiprocessing as mp
import os
from dataclasses import dataclass, field
from threading import BoundedSemaphore, Lock
from time import monotonic, sleep

from .contracts.api import ContractError

MAX_IPC = 16384


from .inference.windows_job import KillOnCloseJob


class WindowsJob(KillOnCloseJob):
    def __init__(self):
        if os.name != 'nt':
            raise ContractError('worker_platform_unsupported')
        super().__init__(process_memory=256 * 1024**2, job_memory=384 * 1024**2, active_limit=4)

    def assign(self, pid):
        self.assign_pid(pid)


def _read_worker(channel, stop):
    """Startup handshake precedes all operation IPC and file access."""
    try:
        channel.send_bytes(b'READY/1')
        payload = channel.recv_bytes(MAX_IPC)
        data = json.loads(payload)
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
                    code = 'worker_crashed' if owner.process.exitcode else 'ipc_failure'
                    raise ContractError(code) from None
                except OSError:
                    raise ContractError('ipc_failure') from None
            if not owner.process.is_alive():
                raise ContractError('worker_crashed')

    def read(self, path, request_id, check, remaining):
        if type(path) is not str or len(path) > 4096 or '\x00' in path:
            raise ContractError('invalid_worker_request')
        check()
        payload = json.dumps({'operation': 'read_text_file', 'path': path}).encode('utf-8')
        if len(payload) > MAX_IPC:
            raise ContractError('invalid_worker_request')
        if not self.slots.acquire(blocking=False):
            raise ContractError('worker_capacity')
        owner = None; child = None; job = None; parent = None
        try:
            try:
                job = WindowsJob()
                parent, child = self.context.Pipe(duplex=True)
                stop = self.context.Event()
                process = self.context.Process(target=self.entry, args=(child, stop), daemon=True)
            except ContractError:
                raise
            except Exception:
                raise ContractError('worker_start_failed') from None
            owner = _Owned(request_id, process, parent, stop, job)
            with self.lock:
                if self.closing:
                    raise ContractError('shutdown_incomplete')
                if request_id in self.owned:
                    raise ContractError('busy')
                self.owned[request_id] = owner
            # Overall deadline includes startup; no fallback resets it.
            deadline = monotonic() + remaining()
            check()
            try:
                process.start()
                child.close(); child = None
                job.assign(process.pid); owner.assigned = True
            except Exception:
                raise ContractError('worker_start_failed') from None
            if self._receive(owner, check, min(deadline, monotonic() + 5)) != b'READY/1':
                raise ContractError('ipc_failure')
            check()
            if stop.is_set():
                raise ContractError('cancelled')
            parent.send_bytes(payload)
            response = json.loads(self._receive(owner, check, deadline))
            check()
            if (type(response) is not dict or len(response) != 1
                    or not (set(response) == {'text'} and type(response['text']) is str
                            and len(response['text']) <= 2000
                            or set(response) == {'error'} and response['error'] in
                            ('invalid_worker_request', 'read_transport_failure', 'ipc_failure'))):
                raise ContractError('ipc_failure')
            if 'error' in response:
                raise ContractError(response['error'])
            return response['text']
        except (ValueError, TypeError, OSError, EOFError):
            raise ContractError('ipc_failure') from None
        finally:
            if child is not None: child.close()
            if owner is None:
                if parent is not None: parent.close()
                if job is not None: job.close()
                self.slots.release()
            elif not self._cleanup(owner):
                # Never publish successful result when cleanup has not been verified.
                raise ContractError('shutdown_incomplete') from None

    def _cleanup(self, owner):
        if not owner.cleanup_lock.acquire(blocking=False):
            return False
        started = monotonic()
        stage = "begin"
        native_error = None
        try:
            if owner.cleaned: return True
            stage = "signal"
            owner.stop.set()
            p = owner.process
            if p.pid is not None:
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
            stage = "close_handles"
            owner.channel.close(); owner.job.close(); owner.cleaned = True
            with self.lock:
                if self.owned.get(owner.request_id) is owner:
                    self.owned.pop(owner.request_id)
            self.slots.release()
            stage = "complete"
            return True
        except Exception as exc:
            value = getattr(exc, "winerror", None)
            native_error = value if type(value) is int else None
            return False  # Retained in owned; caller gets SHUTDOWN_INCOMPLETE.
        finally:
            owner.cleanup_diagnostic = (stage, monotonic() - started, native_error)
            owner.cleanup_lock.release()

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
