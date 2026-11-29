"""Terminal process lifetime and host-owned command receipts for the new batch."""
import gzip
import json
import os
from pathlib import Path
import subprocess
import threading

from codeclash.utils.environment import ClashDockerEnvironment


class InfrastructureFailure(RuntimeError):
    """Do not turn infrastructure failures into valid zero-profit feedback."""


def assert_container_idle(container):
    state = json.loads(subprocess.check_output(['docker', 'inspect', '--format', '{{json .State}}', container]))
    if not state['Running'] or state['Paused']:
        raise InfrastructureFailure('Editor is not running at its publication barrier')
    table = subprocess.check_output(['docker', 'top', container, '-eo', 'pid,stat'], text=True)
    unexpected = []
    for row in table.splitlines()[1:]:
        pid, status = row.split()
        if int(pid) != state['Pid'] and not status.startswith('Z'):
            unexpected.append({'pid': int(pid), 'status': status})
    if unexpected:
        raise InfrastructureFailure('Editor has unaccounted running processes: ' + json.dumps(unexpected))
    return {'running_processes_except_init': 0}


class SupervisedDockerEnvironment(ClashDockerEnvironment):
    def __init__(self, *, command_receipts, **kwargs):
        self.command_receipts = Path(command_receipts)
        self.command_receipts.mkdir(parents=True, exist_ok=True)
        self._command_number = 0
        self._command_lock = threading.Lock()
        super().__init__(**kwargs)

    def execute(self, action, cwd='', *, timeout=None):
        if isinstance(action, str):
            action = {'command': action}
        timeout = timeout or self.config.timeout
        args = [self.config.executable, 'exec', '-i', '-w', cwd or self.config.cwd]
        for name in self.config.forward_env:
            if os.environ.get(name):
                args += ['-e', f'{name}={os.environ[name]}']
        for name, value in self.config.env.items():
            args += ['-e', f'{name}={value}']
        args += [self.container_id, 'python', '-I', '/opt/marketclash/command_supervisor.py']
        request = {'command': action.get('command', ''), 'timeout': timeout, 'interpreter': self.config.interpreter}
        with self._command_lock:
            self._command_number += 1
            try:
                process = subprocess.run(args, input=json.dumps(request), capture_output=True, text=True,
                                         timeout=timeout + 10)
            except subprocess.TimeoutExpired as error:
                # Killing the local docker client does not kill docker exec.
                # Abort the phase; the caller removes the entire editor.
                raise InfrastructureFailure('Docker command supervisor failed to return by its deadline') from error
            try:
                result = json.loads(process.stdout)
            except (ValueError, TypeError) as error:
                raise InfrastructureFailure('Invalid command-supervisor response: ' + process.stderr[-1000:]) from error
            if process.returncode or result.get('supervisor_error'):
                raise InfrastructureFailure('Command supervision failed: ' + str(result.get('supervisor_error')))
            if not result.get('supervision', {}).get('all_children_reaped'):
                raise InfrastructureFailure('Command completion lacks a child-process receipt')
            assert_container_idle(self.container_id)
            receipt = {'number': self._command_number, 'request': request, 'result': result}
            path = self.command_receipts / f'{self._command_number:04d}.json.gz'
            with gzip.open(path, 'wt') as stream:
                json.dump(receipt, stream)
            result['extra'] = {'command_supervision': result.pop('supervision')}
            self._check_finished(result)
            return result
