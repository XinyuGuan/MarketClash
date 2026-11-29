"""Archive finished primary runs to the approved upload-only destination.

Only prune bulky local copies after rsync's transfer verification and a second
checksum comparison both succeed. All code snapshots and score/usage records
stay local; the complete original run is retained in the remote archive.
"""
import hashlib
import fcntl
import json
import os
import shutil
import subprocess
import tarfile
import time
from datetime import UTC, datetime
from pathlib import Path

BASE = Path('/opt/marketclash-generalization')
ROOT = BASE / 'grid-r2-primary'
STAGING = Path(os.environ.get('MARKETCLASH_ARCHIVE_STAGING', str(BASE / 'archive-staging')))
SSH = ('ssh -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes '
       f'-o UserKnownHostsFile={BASE}/archive_known_hosts -i {BASE}/archive_ed25519')


def save(path, data):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, indent=2) + '\n')
    tmp.replace(path)


def archive(run):
    STAGING.mkdir(exist_ok=True)
    target = STAGING / f'{run.name}.tar.gz'
    temporary = target.with_suffix('.partial')
    with tarfile.open(temporary, 'w:gz', compresslevel=1) as t:
        # A migrated run is a symlink into /data. Archive its actual contents,
        # not a link whose target would be absent on the archive server.
        t.add(run.resolve(strict=True), arcname=run.name)
    temporary.replace(target)
    digest = hashlib.file_digest(target.open('rb'), 'sha256').hexdigest()
    checksum = target.with_suffix(target.suffix + '.sha256')
    checksum.write_text(f'{digest}  {target.name}\n')
    args = ['rsync', '-t', '--checksum', '--itemize-changes', '-e', SSH,
            str(target), str(checksum), 'root@159.223.134.84:./']
    subprocess.run(args, check=True, capture_output=True)
    verification = subprocess.run(args[:1] + ['--dry-run'] + args[1:],
                                  check=True, capture_output=True, text=True)
    if verification.stdout.strip():
        raise RuntimeError('Archive checksum comparison still reports changes; local files retained')
    receipt = {'verified_utc': datetime.now(UTC).isoformat(), 'sha256': digest,
               'bytes': target.stat().st_size, 'verification': 'rsync transfer plus checksum dry-run',
               'host': '159.223.134.84',
               'path': f'{BASE}/archives-r2-primary/{target.name}',
               'retained_locally': 'all code snapshots, per-round scores and usage/request metadata'}
    save(run / 'archive_receipt.json', receipt)
    # These paths belong only to this completed, checksum-verified run.
    shutil.rmtree(run / 'visible', ignore_errors=True)
    for rd in (run / 'rounds').iterdir():
        for name in ['feedback', 'public']:
            shutil.rmtree(rd / name, ignore_errors=True)
        (rd / 'private_metrics.json.gz').unlink(missing_ok=True)
        for p in rd.glob('players/*/trajectory.json.gz'):
            p.unlink()
    target.unlink()
    checksum.unlink()
    print(json.dumps({'event': 'archived', 'run': run.name, **receipt}), flush=True)


def main():
    while True:
        jobs = json.loads((ROOT / 'config.json').read_text())['jobs']
        archived = 0
        for job in jobs:
            run = ROOT / 'runs' / job['run_id']
            if (run / 'archive_receipt.json').exists():
                archived += 1
                continue
            if not (run / 'completed.json').exists():
                continue
            if json.loads((run / 'status.json').read_text())['state'] != 'completed':
                continue
            try:
                with (run / '.lock').open('a') as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    archive(run)
                archived += 1
            except BlockingIOError:
                continue
            except Exception as exc:
                print(json.dumps({'event': 'archive_failed_local_data_retained',
                                  'run': run.name, 'error': str(exc)}), flush=True)
                break
        save(ROOT / 'archive-status.json', {'utc': datetime.now(UTC).isoformat(),
             'archived_runs': archived, 'total_runs': len(jobs),
             'local_free_bytes': shutil.disk_usage(ROOT).free})
        if archived == len(jobs):
            return
        time.sleep(60)


if __name__ == '__main__':
    main()
