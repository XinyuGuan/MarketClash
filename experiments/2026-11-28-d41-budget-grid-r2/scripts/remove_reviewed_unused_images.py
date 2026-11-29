"""Remove only explicitly approved ProgramBench images from a reviewed manifest.

Dry-run by default. Recheck all running AND stopped container references and
exact tags immediately before each removal. Never use force or system prune.
"""
import argparse
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def command(args):
    return subprocess.run(args, capture_output=True, text=True, check=True).stdout


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--manifest', type=Path, required=True)
    p.add_argument('--receipt', type=Path, required=True)
    p.add_argument('--apply', action='store_true')
    args = p.parse_args()
    manifest = json.loads(args.manifest.read_text())
    result = {'utc': datetime.now(timezone.utc).isoformat(), 'node': manifest['node'],
              'apply': args.apply, 'free_bytes_before': shutil.disk_usage('/').free, 'images': []}
    for item in manifest['images']:
        ident = item['id']
        row = {'id': ident, 'tags': item['tags']}
        ids = command(['docker', 'ps', '-aq', '--no-trunc']).split()
        if ids:
            inspected = subprocess.run(['docker', 'inspect', *ids], capture_output=True, text=True)
            # --rm evaluation containers can disappear between list and inspect.
            # Docker still returns JSON for the surviving containers. Other
            # inspection errors stop cleanup; removal itself also checks use.
            if inspected.returncode and any('no such object:' not in line.lower()
                                            for line in inspected.stderr.splitlines() if line.strip()):
                raise RuntimeError(inspected.stderr)
            used = {x['Image'] for x in json.loads(inspected.stdout)}
        else:
            used = set()
        if ident in used:
            row['status'] = 'skipped_container_reference'
        else:
            info = subprocess.run(['docker', 'image', 'inspect', ident], capture_output=True, text=True)
            if info.returncode:
                row['status'] = 'already_absent'
            else:
                tags = json.loads(info.stdout)[0].get('RepoTags') or []
                if (not tags or sorted(tags) != sorted(item['tags']) or
                        not all(t.startswith(('programbench/', 'programbench-compiled/')) for t in tags)):
                    row['status'] = 'skipped_changed_or_out_of_scope_tags'
                elif not args.apply:
                    row['status'] = 'would_remove'
                else:
                    # Docker itself refuses removal if a new container now uses it.
                    removed = subprocess.run(['docker', 'image', 'rm', *tags], capture_output=True, text=True)
                    row.update(status='removed' if removed.returncode == 0 else 'removal_refused',
                               stdout=removed.stdout, stderr=removed.stderr)
        result['images'].append(row)
        result['free_bytes_after'] = shutil.disk_usage('/').free
        temporary = args.receipt.with_suffix('.tmp')
        temporary.write_text(json.dumps(result, indent=2) + '\n')
        temporary.replace(args.receipt)
    print(json.dumps({'node': manifest['node'], 'apply': args.apply,
                      'free_bytes_before': result['free_bytes_before'],
                      'free_bytes_after': result.get('free_bytes_after'),
                      'statuses': {s: sum(r['status'] == s for r in result['images'])
                                   for s in {r['status'] for r in result['images']}}}))


if __name__ == '__main__':
    main()
