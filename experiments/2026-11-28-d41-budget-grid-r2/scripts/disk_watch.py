"""Record disk pressure and conditional forecasts; never delete or interrupt jobs.

This is an operations monitor, not an experimental stopping rule. Forecasts
describe observed write rates, not a guarantee that temporary peaks fit.
"""
import argparse
import collections
import json
import os
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

GIB = 1024 ** 3


def forecast(samples, reserve_bytes):
    current = samples[-1]
    now = current['epoch']
    rates = {}
    # Use a complete observation window when possible; never infer a rate from
    # a single observation or call a temporary recovery permanent free space.
    for minutes in (5, 15, 60):
        eligible = [s for s in samples[:-1] if s['epoch'] <= now - minutes * 60]
        if eligible:
            old = eligible[-1]
            rates[str(minutes)] = ((old['free_bytes'] - current['free_bytes']) /
                                   (now - old['epoch']))
    positive = [v for v in rates.values() if v > 0]
    # Retain a recent sustained write-rate scenario despite reclamation after
    # a failed job; compare pairs at least five minutes apart, within six hours.
    historical = []
    for index, sample in enumerate(samples):
        if sample['epoch'] < now - 6 * 3600:
            continue
        older = [s for s in samples[:index] if s['epoch'] <= sample['epoch'] - 300]
        if older:
            old = older[-1]
            if sample['epoch'] - old['epoch'] <= 3600:
                historical.append((old['free_bytes'] - sample['free_bytes']) /
                                  (sample['epoch'] - old['epoch']))
    scenario_rate = max([0, *positive, *historical])
    free = current['free_bytes']
    remaining = max(0, free - reserve_bytes)
    until_reserve = remaining / scenario_rate if scenario_rate else None
    until_empty = free / scenario_rate if scenario_rate else None
    status = ('reserve_breached' if free <= reserve_bytes else
              'under_one_hour_to_reserve' if until_reserve is not None and until_reserve < 3600 else
              'observing' if not rates else 'above_reserve')
    return {'window_net_bytes_per_second': rates,
            'recent_peak_sustained_bytes_per_second': scenario_rate,
            'reserve_bytes': reserve_bytes,
            'seconds_to_reserve_at_recent_peak': until_reserve,
            'seconds_to_empty_at_recent_peak': until_empty,
            'status': status,
            'interpretation': 'Conditional projection; concurrent extraction and new agent files can exhaust space sooner.',
            'enforces_scheduler_admission': False}


def atomic_json(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2) + '\n')
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--watch-path', type=Path)
    parser.add_argument('--label', default='storage')
    parser.add_argument('--reserve-gib', type=float, required=True)
    parser.add_argument('--interval', type=int, default=30)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    directory = args.root / args.label
    watch_path = args.watch_path or args.root
    directory.mkdir(parents=True, exist_ok=True)
    history = directory / 'samples.jsonl'
    samples = collections.deque(maxlen=720)  # Six hours, bounded memory.
    if history.exists():
        for line in history.read_text().splitlines()[-720:]:
            try:
                samples.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    while True:
        usage = shutil.disk_usage(watch_path)
        fs = os.statvfs(watch_path)
        now = datetime.now(timezone.utc)
        sample = {'utc': now.isoformat(), 'epoch': now.timestamp(),
                  'watch_path': str(watch_path),
                  'free_bytes': usage.free, 'used_bytes': usage.used,
                  'total_bytes': usage.total, 'free_inodes': fs.f_favail,
                  'total_inodes': fs.f_files}
        samples.append(sample)
        result = {**sample, **forecast(list(samples), int(args.reserve_gib * GIB))}
        with history.open('a') as stream:
            stream.write(json.dumps(sample) + '\n')
        atomic_json(directory / 'latest.json', result)
        # Printed into the service log, as well as read by progress_cluster.py.
        print(json.dumps(result), flush=True)
        if args.once:
            return
        time.sleep(args.interval)


if __name__ == '__main__':
    main()
