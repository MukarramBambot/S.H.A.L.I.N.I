"""Trusted spawn fault fixtures. Not selectable by model or production IPC."""
import json
import os
import subprocess
import sys
import time


def stalled(channel, stop):
    channel.send_bytes(b'READY/1'); channel.recv_bytes(16384)
    while True: time.sleep(.05)


def no_ready(channel, stop):
    while True: time.sleep(.05)


def crashed(channel, stop):
    channel.send_bytes(b'READY/1'); channel.recv_bytes(16384); os._exit(23)


def oversized(channel, stop):
    channel.send_bytes(b'READY/1'); channel.recv_bytes(16384)
    channel.send_bytes(b'x' * 32768)


def malformed(channel, stop):
    channel.send_bytes(b'READY/1'); channel.recv_bytes(16384); channel.send_bytes(b'not-json')


def bad_ready(channel, stop):
    channel.send_bytes(b'WRONG'); time.sleep(10)


def descendant(channel, stop):
    channel.send_bytes(b'READY/1'); channel.recv_bytes(16384)
    child = subprocess.Popen([sys.executable, '-I', '-S', '-c', 'import time; time.sleep(60)'],
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    channel.send_bytes(json.dumps({'text': str(child.pid)}).encode())
    # Exit first: killing/reaping only this parent would leave the child behind.


def descendant_held(channel, stop):
    channel.send_bytes(b'READY/1'); channel.recv_bytes(16384)
    child = subprocess.Popen([sys.executable, '-I', '-S', '-c', 'import time; time.sleep(60)'],
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    channel.send_bytes(json.dumps({'text': str(child.pid)}).encode())
    while True: time.sleep(.05)


def crash_supervisor_owner(channel):
    import psutil
    from brain.worker_supervisor import ReadWorkerSupervisor
    s=ReadWorkerSupervisor(_entry=descendant_held)
    def crash_at_cleanup(owner):
        children=psutil.Process(owner.process.pid).children(recursive=True)
        channel.send_bytes(json.dumps([owner.process.pid]+[p.pid for p in children]).encode())
        os._exit(31)
    s._cleanup=crash_at_cleanup
    s.read('unused','owner-crash',lambda:None,lambda:10)


def cooperative(channel, stop):
    channel.send_bytes(b'READY/1');channel.recv_bytes(16384)
    stop.wait(10)


def before_ready_exit(channel, stop):
    os._exit(19)
