"""Read-only audit of completed trajectories and their checksum-verified archives.

Check every phase/snapshot and score block, then look for disk failures in
native-agent observations and simulator error samples. No model or simulation
is run. The report distinguishes artifact integrity from observed runtime errors.
Use Python 3.12, matching the formal coordinator. For the two-core node, use
docker exec mc-r2-coordinator-twocore python <this-script> --node twocore;
its host Python 3.10 can differ in the last bit of statistics.stdev.
"""
import argparse
import collections
import gzip
import hashlib
import importlib.util
import json
import re
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

BASE = Path('/opt/marketclash-generalization')
spec = importlib.util.spec_from_file_location('frozen_protocol', BASE / 'source/codeclash/experiments/market_generalization/protocol.py')
protocol = importlib.util.module_from_spec(spec)
spec.loader.exec_module(protocol)
PATTERN = re.compile(r'no space left on device|\bENOSPC\b|\[Errno 28\]|disk quota exceeded', re.I)


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def new_report(run_id, rounds):
    return {'run_id': run_id, 'rounds': rounds, 'problems': [], 'disk_mentions': [],
            'trajectories_checked': 0, 'metrics_checked': 0, 'snapshot_hashes_checked': 0,
            'simulator_errors': 0, 'simulator_timeouts': 0, 'simulator_disabled_bot_days': 0,
            'simulator_error_samples': [], 'phase_exit_statuses': {}, 'resumed_phases': []}


def scan_text(report, text, location, role):
    for match in PATTERN.finditer(text):
        report['disk_mentions'].append({'location': location, 'role': role,
            'excerpt': text[max(0, match.start() - 140):match.end() + 200]})


def inspect_trajectory(report, obj, location):
    report['trajectories_checked'] += 1
    for index, message in enumerate(obj.get('messages', [])):
        content = message.get('content', '')
        if not isinstance(content, str):
            content = json.dumps(content)
        scan_text(report, content, location + f':message{index}', message.get('role'))
    scan_text(report, json.dumps(obj.get('info', {})), location + ':info', 'metadata')


def inspect_metrics(report, records, scores, location):
    report['metrics_checked'] += 1
    pairs = {(x['day'], x['seat_pass']) for x in records}
    if len(records) != 64 or pairs != {(day, seat) for day in range(32) for seat in range(2)}:
        report['problems'].append('Missing/duplicated day or seat pass: ' + location)
    if protocol.paired_scores(records) != scores:
        report['problems'].append('Saved scores do not match daily metrics: ' + location)
    for record in records:
        for actor, bot in record['bots'].items():
            report['simulator_errors'] += bot.get('errors', 0)
            report['simulator_timeouts'] += bot.get('timeouts', 0)
            report['simulator_disabled_bot_days'] += bool(bot.get('disabled'))
            for message in bot.get('error_samples', []):
                where = location + f":day{record['day']}:pass{record['seat_pass']}:{actor}"
                scan_text(report, message, where, 'simulator')
                if len(report['simulator_error_samples']) < 12:
                    report['simulator_error_samples'].append({'location': where, 'message': message[:400]})


def audit_node(node):
    root = BASE / ('grid-r2-' + node)
    config = json.loads((root / 'config.json').read_text())
    initial = digest(root / 'initial.tar.gz')
    events = []
    for line in (root / 'events.jsonl').read_text().splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    reports, archive_requests = [], []
    for job in config['jobs']:
        run = root / 'runs' / job['run_id']
        state = json.loads((run / 'status.json').read_text()) if (run / 'status.json').exists() else {}
        if state.get('state') != 'completed':
            continue
        report = new_report(job['run_id'], job['rounds'])
        report['node'] = node
        reset = json.loads((run / 'restart.json').read_text()).get('reset_utc', '') if (run / 'restart.json').exists() else ''
        report['reset_utc'] = reset or None
        report['current_attempt_run_errors'] = [e.get('error') for e in events if
            e.get('run_id') == job['run_id'] and e.get('event') == 'run_error' and e['utc'] >= reset]
        if report['current_attempt_run_errors']:
            report['problems'].append('Current completed attempt contains a run_error event')
        if not (run / 'completed.json').exists():
            report['problems'].append('Missing run completion record')
        previous = {f'p{i}': initial for i in range(4)}
        round_scores = {}
        exit_statuses = collections.Counter()
        for index in range(job['rounds'] + 1):
            rd = run / 'rounds' / f'{index:02d}'
            completion = json.loads((rd / 'completed.json').read_text())
            round_scores[str(index)] = completion['scores']
            if completion.get('simulation_days') != 64:
                report['problems'].append(f'Round {index}: simulation count differs from 64')
            if set(completion['scores']) != set(previous):
                report['problems'].append(f'Round {index}: wrong actor scores')
            for actor in previous:
                phase = rd / 'players' / actor
                hashed = digest(phase / 'workspace.tar.gz')
                report['snapshot_hashes_checked'] += 1
                if index == 0:
                    if hashed != initial:
                        report['problems'].append(f'Initial snapshot mismatch: {actor}')
                else:
                    completed = json.loads((phase / 'completed.json').read_text())
                    started = json.loads((phase / 'started.json').read_text())
                    exit_statuses[completed['exit_status']] += 1
                    if completed['workspace_sha256'] != hashed:
                        report['problems'].append(f'Snapshot hash mismatch: round {index} {actor}')
                    if started['previous_workspace_sha256'] != previous[actor]:
                        report['problems'].append(f'Snapshot chain mismatch: round {index} {actor}')
                    if reset and started['utc'] < reset:
                        report['problems'].append(f'Pre-reset phase retained: round {index} {actor}')
                    for name in ('resume.json', 'resumed.json'):
                        if (phase / name).exists():
                            report['resumed_phases'].append(str(phase / name))
                    trajectory = phase / 'trajectory.json.gz'
                    if trajectory.exists():
                        with gzip.open(trajectory, 'rt') as stream:
                            inspect_trajectory(report, json.load(stream), str(trajectory.relative_to(run)))
                previous[actor] = hashed
            metrics = rd / 'private_metrics.json.gz'
            if metrics.exists():
                with gzip.open(metrics, 'rt') as stream:
                    inspect_metrics(report, json.load(stream), completion['scores'], str(metrics.relative_to(run)))
        report['phase_exit_statuses'] = dict(exit_statuses)
        receipt = run / 'archive_receipt.json'
        if receipt.exists():
            archive = json.loads(receipt.read_text())
            archive_requests.append({'run_id': job['run_id'], 'rounds': job['rounds'],
                'path': archive['path'], 'sha256': archive['sha256'], 'round_scores': round_scores})
            report['archived'] = True
        else:
            report['archived'] = False
            if report['metrics_checked'] != job['rounds'] + 1 or report['trajectories_checked'] != 4 * job['rounds']:
                report['problems'].append('Incomplete local metrics or agent trajectories')
        reports.append(report)
    return {'utc': datetime.now(timezone.utc).isoformat(), 'python': sys.version,
            'node': node, 'runs': reports, 'archive_requests': archive_requests}


def audit_archives(requests):
    reports = []
    allowed = BASE / 'archives-r2-primary'
    for request in requests:
        path = Path(request['path'])
        if path.parent != allowed or path.name != request['run_id'] + '.tar.gz':
            raise ValueError('Archive path is outside this experiment')
        report = new_report(request['run_id'], request['rounds'])
        report['archive_sha256_matches_receipt'] = digest(path) == request['sha256']
        if not report['archive_sha256_matches_receipt']:
            report['problems'].append('Archive checksum mismatch')
        # Stream members without extracting any agent-generated files.
        with tarfile.open(path, 'r|gz') as archive:
            for member in archive:
                if not member.isfile():
                    continue
                if member.name.endswith('/trajectory.json.gz'):
                    with gzip.GzipFile(fileobj=archive.extractfile(member)) as stream:
                        inspect_trajectory(report, json.load(stream), member.name)
                elif member.name.endswith('/private_metrics.json.gz'):
                    index = int(Path(member.name).parent.name)
                    with gzip.GzipFile(fileobj=archive.extractfile(member)) as stream:
                        inspect_metrics(report, json.load(stream), request['round_scores'][str(index)], member.name)
        if report['metrics_checked'] != request['rounds'] + 1 or report['trajectories_checked'] != 4 * request['rounds']:
            report['problems'].append('Incomplete archive metrics or agent trajectories')
        reports.append(report)
    return {'utc': datetime.now(timezone.utc).isoformat(), 'python': sys.version, 'archived_runs': reports}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--node', choices=['primary', 'fourcore', 'twocore'])
    parser.add_argument('--archives', action='store_true')
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError('Use the formal coordinator Python 3.12 for exact score recomputation; do not audit scores with the host Python 3.10.')
    result = audit_archives(json.load(sys.stdin)) if args.archives else audit_node(args.node)
    print(json.dumps(result))
