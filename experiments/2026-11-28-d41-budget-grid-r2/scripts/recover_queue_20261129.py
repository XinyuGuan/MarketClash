"""Repair authorized queues; discard only five named failed attempts, never resume.

Without --apply, deploy the reviewed infrastructure fixes and check the exact
reset targets without deleting data or starting a training job.
"""
import argparse
import hashlib
import json
import shlex
from pathlib import Path

from deploy_cluster import BASE, EXP, REL, ROOT, put, remote, unit

TARGETS = {
    'primary': ['budget-D41-k4-r20-t25-rep00', 'budget-D41-k4-r25-t25-rep00', 'budget-D41-k4-r25-t40-rep01'],
    'fourcore': ['budget-D41-k4-r15-t35-rep00', 'budget-D41-k4-r20-t20-rep00'],
}
FILES = [
    'codeclash/agents/minisweagent.py',
    'codeclash/experiments/market_generalization/train.py',
    'codeclash/experiments/market_generalization/infrastructure.py',
    REL + '/scripts/resume_queue.py',
    REL + '/scripts/discard_failed_runs.py',
]


def baseline(host):
    code = f'''import hashlib,json,subprocess
from pathlib import Path
root=Path('{BASE}/grid-r2-{host}')
for name in ('marketclash-r2-{host}','marketclash-r2-{host}-recovery'):
 p=subprocess.check_output(['systemctl','show',name,'--property=MainPID','--value'],text=True).strip()
 if p!='0':raise RuntimeError('Coordinator is still running: '+name)
print(json.dumps({{
 'config_sha256':hashlib.sha256((root/'config.json').read_bytes()).hexdigest(),
 'initial_sha256':hashlib.sha256((root/'initial.tar.gz').read_bytes()).hexdigest(),
 'completed':{{p.parent.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.glob('runs/*/completed.json')}}
}}))
'''
    return json.loads(remote(host, 'python3 -', code.encode()))


def main(apply):
    record = {'applied': apply, 'sources': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in FILES}, 'nodes': {}}
    for host, targets in TARGETS.items():
        before = baseline(host)
        for path in FILES:
            put(host, BASE + '/source/' + path, (ROOT / path).read_bytes())
        script = BASE + '/source/' + REL + '/scripts/discard_failed_runs.py'
        args = f'python3 {script} --root {BASE}/grid-r2-{host} --runs ' + ' '.join(map(shlex.quote, targets))
        dry = json.loads(remote(host, args))
        print(json.dumps({'host': host, 'dry_run': dry}), flush=True)
        record['nodes'][host] = {'before': before, 'dry_run': dry}
        if apply:
            if host == 'primary':
                remote(host, 'systemctl stop marketclash-r2-storage-migrate')
            receipt = json.loads(remote(host, args + ' --apply'))
            record['nodes'][host]['reset_receipt'] = receipt
            after = baseline(host)
            if after != before:
                raise RuntimeError('Frozen configuration or completed-run markers changed')
            record['nodes'][host]['frozen_inputs_and_completed_markers_unchanged'] = True
            # No original coordinators remain active. There is nothing left to drain.
            draining = BASE + '/grid-r2-' + host + '/recovery-draining-20261129.json'
            put(host, draining, '[]\n')
            if host == 'primary':
                migrated = remote(host, f'python3 {BASE}/source/{REL}/scripts/migrate_primary_storage.py').decode()
                record['nodes'][host]['migration'] = migrated
                command = (f'{BASE}/venv/bin/python {BASE}/source/{REL}/scripts/resume_queue.py '
                           f'--root {BASE}/grid-r2-primary --workers 12 --sim-workers 8 --model-concurrency 48 '
                           f'--draining {draining} --data-root /data/marketclash-generalization')
                extra = (f'EnvironmentFile={BASE}/credentials.env\n'
                         'Environment=TMPDIR=/data/marketclash-generalization/tmp\n'
                         'Environment=MARKETCLASH_DISK_WORKSPACES=1')
            else:
                command = (f'/usr/bin/docker run --rm --name mc-r2-coordinator-fourcore-recovery --network host '
                           f'-v /var/run/docker.sock:/var/run/docker.sock -v {BASE}:{BASE} '
                           f'-w {BASE}/source -e PYTHONPATH={BASE}/source -e TMPDIR={BASE}/tmp '
                           '-e MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT=2 '
                           '-e MARKETCLASH_LOCAL_RELAY=1 -e OPENROUTER_API_KEY=ssh-tunnel-only '
                           'codeclash/generalization-coordinator:20261128 '
                           f'python {BASE}/source/{REL}/scripts/resume_queue.py '
                           f'--root {BASE}/grid-r2-fourcore --workers 6 --sim-workers 2 --model-concurrency 24 '
                           f'--draining {draining}')
                extra = ''
            record['nodes'][host]['service'] = unit(host, f'marketclash-r2-{host}-recovery', command, extra)
            print(json.dumps({'host': host, 'service': record['nodes'][host]['service']}), flush=True)
        # Save each completed node operation before touching the next one.
        suffix = 'applied' if apply else 'dry-run'
        (EXP / f'analysis/queue-recovery-20261129-{suffix}.json').write_text(json.dumps(record, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    main(parser.parse_args().apply)
