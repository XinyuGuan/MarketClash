"""Bounded equal-market scoring benchmark, with all four frozen opponents."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--arena', type=Path, required=True)
    p.add_argument('--markets', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--workers', type=int, required=True)
    args = p.parse_args()
    markets = json.loads(args.markets.read_text())['markets']
    jobs = [(m, opponent, seed) for seed in (9300000, 9300001)
            for opponent in ('market_maker', 'arbitrage', 'momentum', 'idle') for m in markets]

    def task(job):
        market, opponent, seed = job
        case = f'{market["id"]}-{opponent}-{seed}'
        out = args.out/'days'/case
        out.mkdir(parents=True, exist_ok=False)
        with tempfile.TemporaryDirectory(prefix='mixed-capacity-') as tmp:
            root = Path(tmp)
            root.chmod(0o755)
            cmd = [sys.executable, str(args.arena/'runtime/run_market.py'), '--sims', '1',
                   '--seed', str(seed), '--steps', '1000', '--decision-timeout', '0.5',
                   '--isolate-bots', '--rng-mode', 'keyed_v1', '--market-params',
                   json.dumps(market['params']), '--output', str(out/'results.json')]
            for i, strategy in enumerate(('market_maker', opponent)):
                bot = root/f'p{i}'
                bot.mkdir()
                for source in ('multi_asset_strategy.py', f'{strategy}.py'):
                    shutil.copy2(args.arena/'multi_baselines'/source, bot/source)
                cmd += ['--agent', f'p{i}={bot}/{strategy}.py']
            start = time.monotonic()
            with (out/'runner.log').open('w') as log:
                proc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, timeout=240)
            row = {'case': case, 'market': market['id'], 'opponent': opponent,
                   'seed': seed, 'seconds': time.monotonic()-start, 'returncode': proc.returncode}
            if proc.returncode == 0:
                stats = json.loads((out/'days/day_0.json').read_text())['bots']
                row.update({k: sum(v[k] for v in stats.values())
                            for k in ('decisions', 'timeouts', 'errors', 'disabled')})
                fields = ('pnl', 'orders', 'fills', 'volume', 'conversions', 'final_position')
                economics = {n: {f: v[f] for f in fields} for n, v in stats.items()}
                row['fingerprint'] = hashlib.sha256(json.dumps(economics, sort_keys=True).encode()).hexdigest()
                row['pnl'] = {n: v['pnl'] for n, v in stats.items()}
            return row

    print(f'START mixed: {len(jobs)} days, {args.workers} workers', flush=True)
    start = time.monotonic()
    with ThreadPoolExecutor(args.workers) as pool:
        rows = list(pool.map(task, jobs))
    elapsed = time.monotonic()-start
    healthy = all(r['returncode'] == 0 and r['decisions'] == 2000
                  and not any(r[k] for k in ('timeouts', 'errors', 'disabled')) for r in rows)
    result = {'scope': '17 markets equally weighted; fixed market_maker vs each of four reference opponents',
              'workers': args.workers, 'simulation_days': len(jobs), 'elapsed_seconds': elapsed,
              'days_per_second': len(jobs)/elapsed, 'healthy': healthy, 'tasks': rows}
    (args.out/'mixed.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'tasks'}), flush=True)
    return 0 if healthy else 2


if __name__ == '__main__':
    raise SystemExit(main())
