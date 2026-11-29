"""Discard named failed attempts under the user's fresh-restart policy.

Preserves accounting and failure metadata. Does not launch a replacement job,
stop a process, or touch completed/active runs. Every selected run must be
unlocked and in state=error, with no surviving editor container.
"""
import argparse
import fcntl
import hashlib
import json
import shutil
import subprocess
import tarfile
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

DATA_ROOT = Path('/data/marketclash-generalization/grid-r2-primary')


def physical_run(root, rid):
    run = root / 'runs' / rid
    if run.parent != root / 'runs' or not run.is_dir():
        raise ValueError('Invalid run directory')
    if not run.is_symlink():
        return run
    expected = DATA_ROOT / 'runs' / rid
    marker = DATA_ROOT / '.storage-owner.json'
    if (root.name != 'grid-r2-primary' or run.resolve() != expected
            or not marker.is_file() or json.loads(marker.read_text()) != {
                'source_root': str(root.resolve()), 'destination': str(DATA_ROOT)}):
        raise ValueError('Refusing unverified run symlink')
    return expected


def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2) + '\n')
    tmp.replace(path)


def discard(root, targets, live_containers, apply=False):
    jobs = {j['run_id'] for j in json.loads((root / 'config.json').read_text())['jobs']}
    if len(set(targets)) != len(targets) or not set(targets) <= jobs:
        raise ValueError('Targets must be distinct members of this frozen shard')
    with ExitStack() as stack:
        records = []
        for rid in targets:
            run = root / 'runs' / rid
            physical_run(root, rid)
            lock = stack.enter_context((run / '.lock').open('a'))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            state = json.loads((run / 'status.json').read_text())
            if state['state'] != 'error' or (run / 'completed.json').exists():
                raise ValueError(f'Refusing to discard nonfailed run {rid}')
            for pattern in ('rounds/*/players/*/started.json', 'rounds/*/players/*/resumed.json'):
                for p in run.glob(pattern):
                    cid = json.loads(p.read_text()).get('container_id')
                    if cid and any(cid.startswith(c) or c.startswith(cid) for c in live_containers):
                        raise ValueError(f'Editor still exists for {rid}')
            requests = []
            for path in run.glob('rounds/*/players/*/requests.jsonl'):
                for line in path.read_text().splitlines():
                    try:
                        requests.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
            records.append({'run_id': rid, 'previous_status': state,
                            'discarded_completed_edits': len(list(run.glob('rounds/*/players/*/completed.json'))),
                            'discarded_http_attempts': len(requests),
                            'discarded_recorded_cost_usd': sum(x.get('usage', {}).get('cost', 0) for x in requests)})
        if not apply:
            return {'dry_run': True, 'runs': records}
        now = datetime.now(timezone.utc)
        directory = root / 'restarts'
        directory.mkdir(exist_ok=True)
        stem = 'discard-failed-attempts-' + now.strftime('%Y%m%dT%H%M%S%fZ')
        archive = directory / (stem + '-metadata.tar.gz')
        with tarfile.open(archive, 'w:gz') as t:
            for rid in targets:
                run = root / 'runs' / rid
                for pattern in ('status.json', 'restart.json', 'rounds/*/completed.json',
                                'rounds/*/players/*/completed.json', 'rounds/*/players/*/started.json',
                                'rounds/*/players/*/requests.jsonl'):
                    for path in run.glob(pattern):
                        t.add(path, arcname=str(path.relative_to(root / 'runs')), recursive=False)
        receipt = {'utc': now.isoformat(), 'node': root.name.removeprefix('grid-r2-'),
                   'reason': 'User requested discarded failed attempts and fresh whole-trajectory restarts; reclaim failed-attempt storage before relaunch.',
                   'old_attempts_excluded_from_formal_results': True, 'runs': records,
                   'metadata_archive': str(archive),
                   'metadata_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                   'free_bytes_before': shutil.disk_usage(root).free,
                   'old_run_directories_deleted': False, 'replacement_jobs_launched': False}
        receipt_path = directory / (stem + '.json')
        save(receipt_path, receipt)
        for rid in targets:
            run = root / 'runs' / rid
            physical = physical_run(root, rid)
            shutil.rmtree(physical)
            physical.mkdir()
            save(run / 'restart.json', {'fresh_attempt': True, 'reset_utc': now.isoformat(),
                                        'receipt': str(receipt_path), 'awaiting_relaunch': True})
            save(run / 'status.json', {'state': 'pending', 'reason': 'awaiting_fresh_restart'})
        receipt['old_run_directories_deleted'] = True
        receipt['free_bytes_after'] = shutil.disk_usage(root).free
        save(receipt_path, receipt)
        return receipt


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--runs', nargs='+', required=True)
    p.add_argument('--apply', action='store_true')
    args = p.parse_args()
    containers = subprocess.check_output(['docker', 'ps', '-aq', '--no-trunc'], text=True).split()
    print(json.dumps(discard(args.root, args.runs, containers, args.apply)))
