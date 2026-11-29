"""Move only idle runs to the existing data disk, preserving their original paths.

Completed/pending runs are locked, rsynced, checksum-verified, and atomically
replaced by symlinks using Linux renameat2. Active runs are skipped. This never
stops a training process or changes a conversation, code snapshot, or seed.
"""
import argparse
import ctypes
import errno
import fcntl
import json
import os
import re
import shutil
import subprocess
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

BASE = Path('/opt/marketclash-generalization')
ROOT = BASE / 'grid-r2-primary'
DESTINATION = Path('/data/marketclash-generalization/grid-r2-primary')


def now():
    return datetime.now(timezone.utc).isoformat()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2) + '\n')
    tmp.replace(path)


@contextmanager
def locked(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def exchange(left, right):
    rename = ctypes.CDLL(None, use_errno=True).renameat2
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(left), -100, os.fsencode(right), 2):
        number = ctypes.get_errno()
        raise OSError(number, os.strerror(number))


def prepare(root, destination):
    marker = destination / '.storage-owner.json'
    expected = {'source_root': str(root.resolve()), 'destination': str(destination)}
    if destination.exists():
        if not marker.exists() or json.loads(marker.read_text()) != expected:
            raise RuntimeError('Destination is not owned by this migration')
    else:
        destination.mkdir(parents=True, mode=0o700)
        save(marker, expected)
    (destination / 'runs').mkdir(exist_ok=True)
    (root / 'storage/migrations').mkdir(parents=True, exist_ok=True)


def migrate_one(root, destination, run_id):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', run_id):
        raise ValueError('Unsafe run ID')
    source = root / 'runs' / run_id
    target = destination / 'runs' / run_id
    if source.is_symlink():
        if source.resolve() != target.resolve() or not target.is_dir():
            raise RuntimeError('Unexpected run symlink')
        return {'run_id': run_id, 'state': 'on_data'}
    if not source.exists():
        target.mkdir(mode=0o700, exist_ok=True)
        source.symlink_to(target, target_is_directory=True)
        return {'run_id': run_id, 'state': 'pending_on_data'}
    try:
        with locked(source / '.lock'):
            status_file = source / 'status.json'
            state = json.loads(status_file.read_text())['state'] if status_file.exists() else 'pending'
            if state not in ('completed', 'pending'):
                return {'run_id': run_id, 'state': 'skipped_' + state}
            old_inode = source.stat().st_ino
            target.mkdir(mode=0o700, exist_ok=True)
            args = ['rsync', '-aH', '--checksum', '--delete', str(source) + '/', str(target) + '/']
            subprocess.run(args, check=True, capture_output=True)
            checked = subprocess.run(args[:1] + ['--dry-run', '--itemize-changes'] + args[1:],
                                     check=True, capture_output=True, text=True)
            if checked.stdout.strip():
                raise RuntimeError('Checksum comparison failed; original retained')
            temporary = source.with_name('.migrated-' + source.name)
            if temporary.exists() or temporary.is_symlink():
                raise RuntimeError('Previous cutover needs inspection')
            receipt = {'run_id': run_id, 'state': 'copied_and_verified', 'utc': now(),
                       'source': str(source), 'destination': str(target),
                       'verification': 'rsync checksum dry-run: no differences',
                       'workspace_archives': len(list(target.glob('rounds/*/players/*/workspace.tar.gz')))}
            receipt_path = root / 'storage/migrations' / (run_id + '.json')
            save(receipt_path, receipt)
            temporary.symlink_to(target, target_is_directory=True)
            try:
                exchange(temporary, source)
            except BaseException:
                if temporary.is_symlink():
                    temporary.unlink()
                raise
            assert source.is_symlink() and source.resolve() == target.resolve()
            assert not temporary.is_symlink() and temporary.stat().st_ino == old_inode
            receipt['state'] = 'on_data_original_path_preserved'
            save(receipt_path, receipt)
            shutil.rmtree(temporary)
            receipt['redundant_source_removed'] = True
            save(receipt_path, receipt)
            return receipt
    except BlockingIOError:
        return {'run_id': run_id, 'state': 'skipped_active_lock'}


def migrate(root=ROOT, destination=DESTINATION):
    prepare(root, destination)
    with locked(root / 'storage/migration.lock'):
        jobs = json.loads((root / 'config.json').read_text())['jobs']
        results = [migrate_one(root, destination, job['run_id']) for job in jobs]
        report = {'utc': now(), 'destination': str(destination), 'runs': results,
                  'root_free_bytes': shutil.disk_usage(root).free,
                  'data_free_bytes': shutil.disk_usage(destination).free}
        save(root / 'storage/migration-status.json', report)
        return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--watch', action='store_true')
    args = parser.parse_args()
    # Refuse to fill /data on the system disk if its expected mount is missing.
    if not os.path.ismount('/data') or os.stat('/data').st_dev == os.stat('/').st_dev:
        raise RuntimeError('/data is not a distinct mounted filesystem')
    while True:
        report = migrate()
        print(json.dumps({'utc': report['utc'], 'runs_on_data': sum(r['state'] in (
            'on_data', 'pending_on_data', 'on_data_original_path_preserved') for r in report['runs']),
            'skipped': [r for r in report['runs'] if r['state'].startswith('skipped')],
            'root_free_bytes': report['root_free_bytes'], 'data_free_bytes': report['data_free_bytes']}), flush=True)
        if not args.watch or all(not r['state'].startswith('skipped') for r in report['runs']):
            break
        time.sleep(30)
