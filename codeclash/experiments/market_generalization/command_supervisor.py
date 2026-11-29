"""Linux tool-command supervisor. Invoked with python -I from a read-only mount.

A terminal action owns its descendants, including double-forked/setsid jobs.
The existing command deadline covers the whole action. No child may outlive it.
This module deliberately depends only on the standard library.
"""
import ctypes
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time


def descendants():
    parents = {}
    for path in Path('/proc').glob('[0-9]*/stat'):
        try:
            data = path.read_text()
            tail = data[data.rfind(')') + 2:].split()
            parents[int(path.parent.name)] = int(tail[1])
        except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError):
            continue
    found = {os.getpid()}
    while True:
        more = {pid for pid, parent in parents.items() if parent in found}
        if more <= found:
            return sorted(found - {os.getpid()}, reverse=True)
        found |= more


def reap(process):
    """Return True only when the subreaper has no living or unreaped children."""
    while True:
        try:
            pid, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return True
        if pid == 0:
            return False
        if pid == process.pid:
            process.returncode = os.waitstatus_to_exitcode(status)


def terminate_descendants(process):
    killed = set()
    for sig, seconds in [(signal.SIGTERM, 0.5), (signal.SIGKILL, 3.0)]:
        deadline = time.monotonic() + seconds
        while True:
            for pid in descendants():
                try:
                    os.kill(pid, sig)
                    killed.add(pid)
                except ProcessLookupError:
                    pass
            if reap(process):
                return sorted(killed)
            if time.monotonic() >= deadline:
                break
            time.sleep(0.02)
    raise RuntimeError('Could not terminate all command descendants')


def run(request):
    # PR_SET_CHILD_SUBREAPER: orphaned grandchildren are reparented here rather
    # than escaping to the container's long-lived PID 1.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), 'Cannot enable child subreaper')
    timeout = float(request['timeout'])
    if timeout <= 0:
        raise ValueError('A positive terminal timeout is required')
    started = time.monotonic()
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(
            [*request.get('interpreter', ['bash', '-lc']), request['command']],
            stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        timed_out = False
        killed = []
        try:
            while not reap(process):
                if time.monotonic() - started >= timeout:
                    timed_out = True
                    killed = terminate_descendants(process)
                    break
                time.sleep(0.01)
        except BaseException:
            terminate_descendants(process)
            raise
        if descendants():
            raise RuntimeError('Command descendants remain after completion')
        output.seek(0)
        value = output.read().decode('utf-8', errors='replace')
    return {
        'output': value,
        'returncode': 124 if timed_out else process.returncode,
        'exception_info': (
            f'Command exceeded {timeout:g} seconds; its remaining descendants were terminated. '
            'Files may contain partial work; inspect them before submitting.' if timed_out else ''
        ),
        'supervision': {
            'version': 1, 'all_children_reaped': True, 'timed_out': timed_out,
            'terminated_pids': killed, 'elapsed_seconds': time.monotonic() - started,
        },
    }


if __name__ == '__main__':
    try:
        result = run(json.load(sys.stdin))
    except BaseException as error:
        print(json.dumps({'supervisor_error': f'{type(error).__name__}: {error}'}))
        raise SystemExit(86)
    print(json.dumps(result))
