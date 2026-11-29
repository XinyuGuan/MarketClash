"""Freeze the revised 200-job grid once and partition without overlapping runs."""
import json
import shutil
import tarfile
from pathlib import Path

from codeclash import REPO_DIR
from codeclash.experiments.market_generalization.protocol import day_schedule, read_json, sha256
from codeclash.experiments.market_generalization.train import initialize
from codeclash.experiments.market_social.artifacts import atomic_json

BASE = Path('/opt/marketclash-generalization')
EXPERIMENT = REPO_DIR / 'experiments/2026-11-28-d41-budget-grid-r2'


def main():
    all_root = BASE / 'grid-r2-all'
    cluster = read_json(EXPERIMENT / 'configs/cluster.json')
    excluded = set()
    for old in [BASE / 'timing-pilot', BASE / 'data']:
        if (old / 'private/day-seeds.json').exists():
            registry = read_json(old / 'private/day-seeds.json')
            excluded.update(s for rs in registry.values() for ss in rs.values() for s in ss)
        elif (old / 'config.json').exists():
            config, secrets = read_json(old / 'config.json'), read_json(old / 'private/seeds.json')
            for j in config['jobs']:
                for r in range(j['rounds'] + 1):
                    excluded.update(x['seed'] for x in day_schedule(secrets[j['run_id']], r,
                                                                    config['development_seed_count'], 4))
    excluded.update(x['seed'] for x in day_schedule('generalization-calibration-only-20261128', 0, 200, 4))
    if not (all_root / 'config.json').exists():
        initialize(all_root, read_json(EXPERIMENT / 'configs/design.json'),
                   read_json(REPO_DIR / 'docs/plans/code-adaptation-generalization-markets.json'),
                   excluded_seeds=excluded)
    config = read_json(all_root / 'config.json')
    assert len(config['jobs']) == 200
    assert {j['run_id'] for j in config['jobs']} == set(sum(cluster['assignment'].values(), []))
    secrets, seeds = read_json(all_root / 'private/seeds.json'), read_json(all_root / 'private/day-seeds.json')
    assert len(sum(cluster['assignment'].values(), [])) == 200
    for host, ids in cluster['assignment'].items():
        root = BASE / f'grid-r2-{host}'
        if (root / 'config.json').exists():
            continue
        (root / 'private').mkdir(parents=True, mode=0o700)
        atomic_json(root / 'private/seeds.json', {i: secrets[i] for i in ids})
        atomic_json(root / 'private/day-seeds.json', {i: seeds[i] for i in ids})
        for p in (root / 'private').iterdir():
            p.chmod(0o600)
        shard = dict(config, jobs=[j for j in config['jobs'] if j['run_id'] in ids],
                     cluster_node=host, execution=cluster['hosts'][host],
                     day_seed_registry_sha256=sha256(root / 'private/day-seeds.json'))
        atomic_json(root / 'config.json', shard)
        shutil.copy2(BASE / 'data/development-precision.json', root / 'development-precision.json')
    with tarfile.open(all_root / 'source-at-launch.tar.gz', 'w:gz') as archive:
        for name in ['codeclash', 'configs/mini', 'docs/plans',
                     'experiments/2026-11-28-d41-budget-grid-r2', 'pyproject.toml']:
            archive.add(REPO_DIR / name, arcname=name,
                        filter=lambda member: None if '__pycache__' in member.name else member)
    print(json.dumps({'runs': len(config['jobs']), 'shards': {k: len(v) for k, v in cluster['assignment'].items()}}))


if __name__ == '__main__':
    main()
