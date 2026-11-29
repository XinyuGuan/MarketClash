"""Read-only evidence audit; never execute agent code or extract agent archives.

Checks archived bytes against recorded hashes, Python syntax, Git's committed
tree, and asynchronous/timeout command evidence. A clean result is not proof
that every background process had finished: historical process lists were not
recorded. Findings are evidence flags, not automatic sample exclusions.
"""
import argparse
import ast
import collections
import gzip
import hashlib
import json
import re
import tarfile
import zlib
from datetime import datetime, timezone
from pathlib import Path

BASE = Path('/opt/marketclash-generalization')
RULES = {
    'nohup': re.compile(r'\bnohup\b'),
    'shell_background': re.compile(r'(?<![&>])&(?![&>])\s*(?:$|\n|(?:echo|sleep|wait)\b)'),
    'python_async': re.compile(r'\b(?:Popen|multiprocessing|ProcessPoolExecutor|ThreadPoolExecutor|threading\.Thread)\b'),
    'process_check': re.compile(r'\b(?:pgrep|pkill|killall|jobs|wait)\b|(?:^|[;\n])\s*ps\s'),
}


def now():
    return datetime.now(timezone.utc).isoformat()


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''): h.update(block)
    return h.hexdigest()


def commands(message):
    result = []
    for call in message.get('tool_calls') or []:
        try:
            args = call['function']['arguments']
            if isinstance(args, str): args = json.loads(args)
            if isinstance(args, dict) and isinstance(args.get('command'), str): result.append(args['command'])
        except (KeyError, ValueError, TypeError): pass
    if not result:
        result = [a['command'] for a in message.get('extra', {}).get('actions', []) if isinstance(a.get('command'), str)]
    return result


def inspect_trajectory(obj):
    messages = obj.get('messages', [])
    result = {'exit_status': obj.get('info', {}).get('exit_status'), 'message_count': len(messages),
              'flags': [], 'last_commands': []}
    all_commands = []
    for i, message in enumerate(messages):
        if message.get('role') != 'assistant': continue
        observations = []
        for m in messages[i+1:]:
            if m.get('role') == 'assistant': break
            if m.get('role') == 'tool': observations.append(str(m.get('content', '')))
        output = '\n'.join(observations)
        for command in commands(message):
            kinds = [name for name, pattern in RULES.items() if pattern.search(command)]
            if 'TimeoutExpired' in output or 'timed out after' in output: kinds.append('tool_timeout')
            item = {'message': i, 'timestamp': message.get('extra', {}).get('timestamp'),
                    'command': command, 'observation_tail': output[-4000:], 'kinds': kinds}
            all_commands.append(item)
            if kinds: result['flags'].append(item)
    result['last_commands'] = all_commands[-3:]
    return result


def parse_tree(data):
    result = []; pos = 0
    while pos < len(data):
        space = data.index(b' ', pos); zero = data.index(b'\0', space)
        result.append((data[pos:space].decode(), data[space+1:zero].decode(errors='surrogateescape'),
                       data[zero+1:zero+21].hex()))
        pos = zero + 21
    return result


def inspect_snapshot(path, recorded_hash):
    result = {'sha256_matches': sha256(path) == recorded_hash, 'archive_readable': False,
              'syntax_errors': [], 'git_comparison': {}, 'empty_files': [], 'python_files': [],
              'member_count': 0}
    files = {}; git_objects = {}; refs = {}; python_content = {}; hardlinks = []
    try:
        # Read through gzip EOF so CRC/truncation errors are checked as well.
        with gzip.open(path, 'rb') as zipped:
            with tarfile.open(fileobj=zipped, mode='r|') as tar:
                for member in tar:
                    result['member_count'] += 1
                    name = member.name.removeprefix('./')
                    if member.islnk():
                        hardlinks.append((name, member.linkname.removeprefix('./'))); continue
                    if member.issym():
                        b = member.linkname.encode(errors='surrogateescape')
                        files[name] = {'sha1': hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),
                                       'size': len(b), 'mtime': member.mtime, 'symlink': member.linkname}
                        continue
                    if not member.isfile(): continue
                    source = tar.extractfile(member)
                    if name.startswith('.git/'):
                        if name.startswith(('.git/refs/', '.git/HEAD', '.git/packed-refs')):
                            refs[name] = source.read(1024*1024).decode(errors='replace').strip()
                        elif re.fullmatch(r'\.git/objects/[0-9a-f]{2}/[0-9a-f]{38}', name):
                            # Only commit/tree objects are needed. Do not inflate giant data blobs.
                            decoder = zlib.decompressobj(); data = decoder.decompress(source.read(4096), 8*1024*1024)
                            if data.startswith((b'commit ', b'tree ')):
                                while not decoder.eof:
                                    block = source.read(65536)
                                    if not block: break
                                    data += decoder.decompress(block, 8*1024*1024-len(data))
                                    if len(data) >= 8*1024*1024: raise ValueError('Oversized Git tree/commit')
                                kind, content = data.split(b'\0', 1)
                                git_objects[name[-41:-39]+name[-38:]] = (kind.split(b' ')[0].decode(), content)
                        elif name.endswith('.pack'): result['git_pack_present'] = True
                        continue
                    digest = hashlib.sha1(b'blob '+str(member.size).encode()+b'\0')
                    kept = [] if name.endswith('.py') and member.size <= 4*1024*1024 else None
                    for block in iter(lambda: source.read(1024*1024), b''):
                        digest.update(block)
                        if kept is not None: kept.append(block)
                    files[name] = {'sha1': digest.hexdigest(), 'size': member.size, 'mtime': member.mtime}
                    if member.size == 0: result['empty_files'].append(name)
                    if kept is not None:
                        code = b''.join(kept); python_content[name] = code
                        result['python_files'].append(name)
                        if not any(part in name.split('/') for part in ('site-packages', 'node_modules', '.venv', 'venv')):
                            try: ast.parse(code, filename=name)
                            except (SyntaxError, ValueError) as error:
                                result['syntax_errors'].append({'file': name, 'error': str(error)})
            for _ in iter(lambda: zipped.read(1024*1024), b''): pass
        for name, target in hardlinks:
            if target in files: files[name] = dict(files[target])
            else: result.setdefault('unresolved_hardlinks', []).append({'file': name, 'target': target})
        result['archive_readable'] = True
    except Exception as error:
        result['archive_error'] = str(error)
        return result
    result['trader'] = files.get('trader.py')
    if 'trader.py' in python_content:
        try:
            tree = ast.parse(python_content['trader.py'])
            imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
            result['trader_imports'] = [n.module if isinstance(n, ast.ImportFrom) else ','.join(a.name for a in n.names) for n in imports]
        except (SyntaxError, ValueError): pass
    head = refs.get('.git/HEAD', '')
    if head.startswith('ref: '):
        ref = head[5:]; head = refs.get('.git/'+ref, '')
        if not head:
            for line in refs.get('.git/packed-refs', '').splitlines():
                if line.endswith(' '+ref): head = line.split()[0]
    comparison = result['git_comparison']
    comparison['head'] = head
    if head not in git_objects:
        comparison['available'] = False; return result
    try:
        kind, commit = git_objects[head]
        if kind != 'commit': raise ValueError('HEAD is not a commit')
        root = next(line.split()[1].decode() for line in commit.splitlines() if line.startswith(b'tree '))
        committer = next(line for line in commit.splitlines() if line.startswith(b'committer '))
        stamp = int(committer.rsplit(b' ', 2)[1]); comparison['commit_epoch'] = stamp
        expected = {}
        def walk(oid, prefix=''):
            kind, data = git_objects[oid]
            if kind != 'tree': raise ValueError('Not a Git tree')
            for mode, name, child in parse_tree(data):
                path = prefix + name
                if mode == '40000': walk(child, path+'/')
                elif mode != '160000': expected[path] = child
        walk(root)
        comparison['available'] = True
        comparison['tracked_files'] = len(expected)
        comparison['differences'] = [{'file': name, 'expected_blob': blob, 'archived': files.get(name)}
                                     for name, blob in expected.items() if files.get(name, {}).get('sha1') != blob]
        comparison['untracked_files'] = [name for name in files if name not in expected]
        comparison['files_modified_after_commit_second'] = [
            {'file': name, **meta} for name, meta in files.items() if meta['mtime'] > stamp+1]
    except Exception as error:
        comparison['available'] = False; comparison['error'] = str(error)
    return result


def audit_node(node, jobs, destination):
    root = BASE / ('grid-r2-'+node); out = {'node': node, 'utc': now(), 'runs': [], 'archives': []}
    for job in jobs:
        run = root/'runs'/job['run_id']
        if not (run/'completed.json').is_file(): raise ValueError('Only completed trajectories can be audited')
        report = {'run_id': job['run_id'], 'rounds': job['rounds'], 'phases': []}
        receipt = run/'archive_receipt.json'
        if receipt.exists(): out['archives'].append({'run_id': job['run_id'], **json.loads(receipt.read_text())})
        for r in range(job['rounds']+1):
            rd = run/'rounds'/f'{r:02d}'
            for actor in ('p0','p1','p2','p3'):
                phase = rd/'players'/actor
                completed = json.loads((phase/'completed.json').read_text()) if r else {}
                result = {'round': r, 'actor': actor, 'completed': completed,
                          'snapshot': inspect_snapshot(phase/'workspace.tar.gz', completed.get('workspace_sha256', sha256(root/'initial.tar.gz')))}
                t = phase/'trajectory.json.gz'
                if t.exists():
                    with gzip.open(t, 'rt') as f: result['trajectory'] = inspect_trajectory(json.load(f))
                report['phases'].append(result)
        out['runs'].append(report)
        destination.write_text(json.dumps(out)+'\n')
        print(json.dumps({'node': node, 'audited': job['run_id'], 'phases': len(report['phases'])}), flush=True)
    return out


def audit_archives(requests, destination):
    out = {'utc': now(), 'runs': []}
    allowed = BASE/'archives-r2-primary'
    for request in requests:
        path = Path(request['path'])
        if path.parent != allowed or path.name != request['run_id']+'.tar.gz': raise ValueError('Invalid archive path')
        run = {'run_id': request['run_id'], 'sha256_matches': sha256(path)==request['sha256'], 'phases': []}
        with tarfile.open(path, 'r|gz') as tar:
            for member in tar:
                if not member.isfile() or not member.name.endswith('/trajectory.json.gz'): continue
                parts = member.name.split('/')
                with gzip.GzipFile(fileobj=tar.extractfile(member)) as f: trajectory = inspect_trajectory(json.load(f))
                run['phases'].append({'round': int(parts[-4]), 'actor': parts[-2], 'trajectory': trajectory})
        out['runs'].append(run)
        destination.write_text(json.dumps(out)+'\n')
        print(json.dumps({'archived_run': request['run_id'], 'phases': len(run['phases'])}), flush=True)
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--node', choices=['primary','fourcore','twocore'])
    p.add_argument('--manifest', type=Path, required=True); p.add_argument('--output', type=Path, required=True)
    p.add_argument('--archives', action='store_true'); a = p.parse_args()
    if a.output.resolve() == a.manifest.resolve():
        raise ValueError('Audit output must not overwrite its manifest')
    a.output.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(a.manifest.read_text())
    if a.archives: audit_archives(data, a.output)
    else: audit_node(a.node, data[a.node], a.output)
