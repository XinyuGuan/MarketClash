"""Prepare the three audited relay failures, without model calls or strategy changes.

All three stopped during inspection, before modifying trader.py. The only
workspace writes were literal here-documents creating analysis/*.py. Rebuild
those exact file contents from the recorded actions on top of the prior snapshot.
Original trajectory, requests and start metadata remain available for audit.
"""
import argparse
import hashlib
import io
import json
import re
import shutil
import tarfile
from datetime import datetime, timezone
from pathlib import Path


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(root, audit):
    out = root / 'runs' / audit['run_id'] / 'rounds/01/players' / audit['actor']
    if (out / 'resume.json').exists():
        return {'already_prepared': str(out)}
    trajectory = out / 'trajectory.json'
    assert sha(trajectory) == audit['trajectory_sha256'], 'Trajectory changed since inspection'
    data = json.loads(trajectory.read_text())
    assert data['info']['exit_status'] == 'OpenRouterAPIError'
    actions = [a for m in data['messages'] for a in m.get('extra', {}).get('actions', [])]
    files = {}
    for action in actions:
        c = action['command']
        if c.startswith('mkdir -p /workspace/analysis && '):
            c = c[len('mkdir -p /workspace/analysis && '):]
        match = re.fullmatch(r"cat (?:> (/workspace/analysis/\w+\.py) <<'EOF'|<<'EOF' > (/workspace/analysis/\w+\.py))\n(.*?)\nEOF\npython3 (/workspace/analysis/\w+\.py)\s*", c, re.S)
        if match:
            path = match[1] or match[2]
            assert path == match[4]
            files[path.removeprefix('/workspace/')] = (match[3] + '\n').encode()
    assert {k:hashlib.sha256(v).hexdigest() for k,v in files.items()} == audit['written_files']
    previous = out.parents[2] / '00/players' / audit['actor'] / 'workspace.tar.gz'
    started = json.loads((out / 'started.json').read_text())
    assert sha(previous) == started['previous_workspace_sha256']
    checkpoint = out / 'recovered.workspace.tar.gz'
    with tarfile.open(previous, 'r:gz') as src, tarfile.open(checkpoint, 'w:gz') as dst:
        for member in src:
            assert member.name.removeprefix('./') not in files
            dst.addfile(member, src.extractfile(member) if member.isfile() else None)
        for name, body in files.items():
            member = tarfile.TarInfo('./' + name)
            member.size, member.mode = len(body), 0o644
            dst.addfile(member, io.BytesIO(body))
    manifest = {'utc':datetime.now(timezone.utc).isoformat(), 'method':'audited_literal_workspace_writes',
                'native_api_calls_retained':data['info']['model_stats']['api_calls'],
                'interrupted_query_consumes_original_turn':True, 'audit':audit}
    for original, copy in [('trajectory.json','interrupted.trajectory.json'), ('requests.jsonl','interrupted.requests.jsonl')]:
        shutil.copy2(out / original, out / copy)
    for kind, file in [('workspace', checkpoint.name), ('trajectory','interrupted.trajectory.json'), ('requests','interrupted.requests.jsonl')]:
        manifest[kind + '_file'] = file
        manifest[kind + '_sha256'] = sha(out / file)
    (out / 'resume.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return {'prepared':str(out), 'restored_analysis_files':len(files), 'model_turns_retained':manifest['native_api_calls_retained']}

if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--audit',type=Path,required=True)
    a=p.parse_args()
    for item in json.loads(a.audit.read_text()):print(json.dumps(prepare(a.root,item)),flush=True)
