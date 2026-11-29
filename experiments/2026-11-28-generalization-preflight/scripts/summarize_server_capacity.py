"""Verify archived server probes and calculate reproducible capacity estimates."""

import hashlib
import json
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    read = lambda name: json.loads((root/'analysis'/name).read_text())
    names = ('mem16', 'nyc4-standard')
    single = {n: read(f'servers-{n}.json') for n in names}
    mixed = {n: read(f'servers-{n}-mixed.json') for n in names}
    local = read('capacity.json')
    for n in names:
        assert single[n]['returncode'] == mixed[n]['returncode'] == 0
        assert mixed[n]['healthy'] and mixed[n]['simulation_days'] == 136
        assert all(r['healthy'] and r['matches_serial'] for r in single[n]['rows'])
    rows = [r for d in single.values() for r in d['rows']]
    tasks = [t for r in rows for t in r['tasks']] + [t for d in mixed.values() for t in d['tasks']]
    assert len(tasks) == 572
    assert all(t['returncode'] == 0 and not any(t[k] for k in ('errors', 'timeouts', 'disabled')) for t in tasks)
    assert sum(t['decisions'] for t in tasks) == 1944000
    first = {t['case']: t['fingerprint'] for t in mixed[names[0]]['tasks']}
    second = {t['case']: t['fingerprint'] for t in mixed[names[1]]['tasks']}
    assert first == second
    serial_cross_host = 0
    cross_architecture = 0
    for r in single[names[0]]['rows']:
        if r['workers'] != 1:
            continue
        key = r['market'], r['agents']
        for other, category in ((single[names[1]], 'server'), (local, 'local')):
            match = next((o for o in other['rows'] if o['workers'] == 1 and (o['market'], o['agents']) == key), None)
            if match:
                for a, b in zip(r['tasks'], match['tasks']):
                    assert a['fingerprint'] == b['fingerprint']
                    if category == 'server':
                        serial_cross_host += 1
                    else:
                        cross_architecture += 1
    rates = {}
    speedups = {}
    for market, k in (('S5', 2), ('S7', 2), ('S5', 10)):
        key = f'{market}-K{k}'
        rates[key] = sum(next(r['days_per_second'] for r in single[n]['rows']
                             if (r['market'], r['agents'], r['workers']) == (market, k, 16 if n == 'mem16' else 3)) for n in names)
        reference = next(r['days_per_second'] for r in local['rows']
                         if (r['market'], r['agents'], r['workers']) == (market, k, 2))
        speedups[key] = rates[key]/reference
    mix_rate = sum(d['days_per_second'] for d in mixed.values())
    design = json.loads((root/'configs/design.json').read_text())
    forecast = {}
    for stage in ('startup', 'pilot', 'formal'):
        if stage == 'startup':
            count = design[stage]['counts']
            total, frozen = count['total_simulation_days'], count['frozen_simulation_days']
        else:
            budget = design[stage]['budget']
            total, frozen = budget['scheduled_simulation_days'], budget['new_module_frozen_simulation_days']
        # Non-frozen/anchor work uses the observed S5 K2..K10 range as a conservative proxy.
        low = frozen/mix_rate + (total-frozen)/rates['S5-K2']
        high = frozen/mix_rate + (total-frozen)/rates['S5-K10']
        forecast[stage] = {'simulation_days': total, 'seconds_observed_rate_low': low,
                           'seconds_observed_rate_high': high, 'seconds_at_70pct_rate': high/0.7}
    extra = design['formal']['budget']['additional_budget_checkpoint_simulation_days_upper']
    forecast['formal_with_extra_budget_points'] = {
        'simulation_days': design['formal']['budget']['simulation_days_including_extra_checkpoint_upper'],
        'seconds_observed_rate_low': forecast['formal']['seconds_observed_rate_low'] + extra/mix_rate,
        'seconds_observed_rate_high': forecast['formal']['seconds_observed_rate_high'] + extra/mix_rate,
        'seconds_at_70pct_rate': (forecast['formal']['seconds_observed_rate_high'] + extra/mix_rate)/0.7,
    }
    logs = list((root/'artifacts/servers-mem16/mixed-output/days').glob('*/days/day_0.json'))
    assert len(logs) == 136
    log_bytes_per_day = sum(p.stat().st_size for p in logs)/len(logs)
    result = {
        'server_simulation_days': len(tasks), 'server_decisions': sum(t['decisions'] for t in tasks),
        'llm_requests': 0, 'single_workload_days': 300, 'mixed_workload_days': 272,
        'matched_mixed_cross_host_days': len(first), 'matched_serial_cross_host_days': serial_cross_host,
        'matched_cross_architecture_days': cross_architecture,
        'server_slots': {'mem16':16, 'nyc4-standard':3},
        'mixed_days_per_second_by_host': {n: d['days_per_second'] for n, d in mixed.items()},
        'combined_mixed_days_per_second': mix_rate,
        'combined_days_per_second_by_workload': rates,
        'same_workload_speedup_vs_local_two_slots': speedups,
        'forecast': forecast,
        'forecast_scope': 'simulation time only; fixed-reference benchmark; does not include API latency or dispatcher implementation',
        'mixed_raw_log_bytes_per_day': log_bytes_per_day,
        'formal_raw_log_TB_extrapolation': log_bytes_per_day*design['formal']['budget']['scheduled_simulation_days']/1e12,
        'throughput_needed_for_28_days': design['formal']['budget']['scheduled_simulation_days']/(28*86400),
        'throughput_needed_for_14_days': design['formal']['budget']['scheduled_simulation_days']/(14*86400),
        'design_sha256':hashlib.sha256((root/'configs/design.json').read_bytes()).hexdigest(),
    }
    (root/'analysis/server-capacity-summary.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
