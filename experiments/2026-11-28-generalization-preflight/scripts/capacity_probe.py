"""Bounded CPU benchmark inside the existing MarketClash Docker image; no LLM calls."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path


def read_int(path):
    try:
        return int(Path(path).read_text())
    except (OSError, ValueError):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arena', type=Path, default=Path('/root/marketclash'))
    parser.add_argument('--out', type=Path, default=Path('/root/preflight'))
    parser.add_argument('--markets', type=Path, required=True)
    parser.add_argument('--days', type=int, default=4)
    parser.add_argument('--workload', action='append', default=[])
    parser.add_argument('--workers', nargs='+', type=int, default=[1, 2, 4])
    args = parser.parse_args()
    configs = {m['id']: m['params'] for m in json.loads(args.markets.read_text())['markets']}
    workloads = args.workload or ['S5:2', 'S5:4', 'S5:10', 'S7:2']
    result = {
        'started_utc': datetime.now(timezone.utc).isoformat(),
        'steps': 1000, 'decision_timeout': 0.5, 'days_per_workload_and_workers': args.days,
        'seed_start': 9200000, 'worker_sequence': args.workers,
        'scope': 'fixed trusted reference policies; isolated bot users; no model requests',
        'runtime_sha256': hashlib.sha256((args.arena/'runtime/run_market.py').read_bytes()).hexdigest(),
        'rows': [],
    }
    destination = args.out/'analysis/capacity.json'
    destination.parent.mkdir(parents=True, exist_ok=True)
    baseline_fingerprints = {}

    def task(market, k, workers, day):
        case = f'{market}-k{k}-w{workers}-d{day}'
        output = args.out/'artifacts/capacity'/case
        output.mkdir(parents=True, exist_ok=False)
        with tempfile.TemporaryDirectory(prefix='market-capacity-') as temporary:
            root = Path(temporary)
            root.chmod(0o755)
            cmd = [sys.executable, str(args.arena/'runtime/run_market.py'),
                   '--sims', '1', '--seed', str(9200000+day), '--steps', '1000',
                   '--decision-timeout', '0.5', '--isolate-bots', '--rng-mode', 'keyed_v1',
                   '--market-params', json.dumps(configs[market]), '--output', str(output/'results.json')]
            for i in range(k):
                botdir = root/f'p{i}'
                botdir.mkdir()
                strategy = ['market_maker', 'arbitrage', 'momentum'][i % 3]
                for source in ['multi_asset_strategy.py', f'{strategy}.py']:
                    shutil.copy2(args.arena/'multi_baselines'/source, botdir/source)
                cmd += ['--agent', f'p{i}={botdir}/{strategy}.py']
            start = time.monotonic()
            with (output/'runner.log').open('w') as stream:
                try:
                    proc = subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT, timeout=240)
                    code = proc.returncode
                except subprocess.TimeoutExpired:
                    code = 124
            record = {'case': case, 'seconds': time.monotonic()-start, 'returncode': code}
            if code == 0:
                log = json.loads((output/'days/day_0.json').read_text())
                stats = log['bots']
                record.update({
                    'timeouts': sum(b['timeouts'] for b in stats.values()),
                    'errors': sum(b['errors'] for b in stats.values()),
                    'disabled': sum(b['disabled'] for b in stats.values()),
                    'decisions': sum(b['decisions'] for b in stats.values()),
                    'expected_decisions': 1000*k,
                    'programs': len(stats),
                    'pnl': {n: b['pnl'] for n,b in stats.items()},
                    'fingerprint': hashlib.sha256(json.dumps({n:{f:b[f] for f in ['pnl','orders','fills','volume','conversions','final_position']} for n,b in stats.items()}, sort_keys=True).encode()).hexdigest(),
                })
            return record

    for workload in workloads:
        market, raw_k = workload.split(':')
        k = int(raw_k)
        for workers in args.workers:
            print(f'START {market} K={k} workers={workers} days={args.days}', flush=True)
            start = time.monotonic()
            with ThreadPoolExecutor(workers) as pool:
                tasks = list(pool.map(lambda day: task(market, k, workers, day), range(args.days)))
            elapsed = time.monotonic()-start
            healthy = all(t['returncode']==0 and t['timeouts']==0 and t['errors']==0 and not t['disabled'] and t['decisions']==t['expected_decisions'] and t['programs']==k for t in tasks)
            fingerprints = [t.get('fingerprint') for t in tasks]
            key = f'{market}:k{k}'
            if workers == 1:
                baseline_fingerprints[key] = fingerprints
            row = {'market': market, 'agents': k, 'workers': workers, 'elapsed_seconds': elapsed,
                   'days_per_second': args.days/elapsed, 'healthy': healthy,
                   'matches_serial': fingerprints == baseline_fingerprints.get(key),
                   'cgroup_memory_peak_bytes_cumulative': read_int('/sys/fs/cgroup/memory.peak'),
                   'tasks': tasks}
            result['rows'].append(row)
            result['updated_utc'] = datetime.now(timezone.utc).isoformat()
            destination.write_text(json.dumps(result, indent=2)+'\n')
            print(json.dumps({a:b for a,b in row.items() if a!='tasks'}), flush=True)
            if not healthy:
                print('STOP: unhealthy workload; not escalating concurrency.', flush=True)
                return 2
    result['completed_utc'] = datetime.now(timezone.utc).isoformat()
    destination.write_text(json.dumps(result, indent=2)+'\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
