"""Deployment only; no extra pilot or model validation calls."""
import argparse
import io
import json
import shlex
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EXP = ROOT / 'experiments/2026-11-28-d41-budget-grid-r2'
BASE = '/opt/marketclash-generalization'
REL = 'experiments/2026-11-28-d41-budget-grid-r2'
KNOWN = '/var/folders/_8/ggz52bvn1wg1fv75dbnxrkm00000gn/T/market-capacity-known-hosts-a0etfl89'
SSH = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-o',
       'StrictHostKeyChecking=yes', '-o', f'UserKnownHostsFile={KNOWN}']
HOSTS = json.loads((EXP / 'configs/cluster.json').read_text())['hosts']


def remote(host, command, data=None):
    r = subprocess.run([*SSH, HOSTS[host]['ssh'], command], input=data,
                       capture_output=True, check=True)
    return r.stdout


def put(host, path, data):
    remote(host, 'umask 077; cat > ' + shlex.quote(path), data.encode() if isinstance(data, str) else data)


def sync(host):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz') as t:
        for name in ['codeclash', 'configs/mini', 'pyproject.toml', 'README.md', 'LICENSE',
                     'docs/plans/code-adaptation-generalization-markets.json', REL]:
            t.add(ROOT / name, arcname=name,
                  filter=lambda m: None if '__pycache__' in m.name or '/analysis/' in m.name else m)
    remote(host, f'mkdir -p {BASE}/source {BASE}/tmp; tar -xzf - -C {BASE}/source', buf.getvalue())


def unit(host, name, execute, extra=''):
    text = f'''[Unit]
Description=MarketClash authorized 200-run grid: {name}
After=docker.service network-online.target
[Service]
Type=simple
WorkingDirectory={BASE}/source
Environment=PYTHONPATH={BASE}/source
Environment=PYTHONUNBUFFERED=1
Environment=MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT=2
{extra}
ExecStart={execute}
Restart=no
KillMode=process
StandardOutput=append:{BASE}/{name}.log
StandardError=append:{BASE}/{name}.log
'''
    put(host, f'/etc/systemd/system/{name}.service', text)
    return remote(host, f'systemctl daemon-reload && systemctl start {name} && systemctl is-active {name}').decode()


def primary():
    sync('primary')
    out = remote('primary', f'cd {BASE}/source && PYTHONPATH={BASE}/source {BASE}/venv/bin/python '
                 f'{BASE}/source/{REL}/scripts/initialize_cluster.py')
    print(out.decode(), flush=True)
    print(unit('primary', 'marketclash-r2-relay',
               f'{BASE}/venv/bin/python {BASE}/source/{REL}/scripts/relay.py',
               f'EnvironmentFile={BASE}/credentials.env'), flush=True)
    print(unit('primary', 'marketclash-r2-primary',
               f'{BASE}/venv/bin/python {BASE}/source/{REL}/scripts/run_shard.py '
               f'--root {BASE}/grid-r2-primary --workers 12 --sim-workers 8 --model-concurrency 48',
               f'EnvironmentFile={BASE}/credentials.env'), flush=True)


def transfer_shard(host):
    sync(host)
    data = remote('primary', f'tar -czf - -C {BASE} grid-r2-{host}')
    remote(host, f'umask 077; tar -xzf - -C {BASE}', data)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['primary', 'sync', 'shard'])
    p.add_argument('--host', choices=list(HOSTS), default='primary')
    a = p.parse_args()
    if a.action == 'primary': primary()
    elif a.action == 'sync': sync(a.host)
    else: transfer_shard(a.host)
