"""Create 200 fresh trajectories; exclude every old-batch and release-test seed."""
import json, shutil
from pathlib import Path
from codeclash import REPO_DIR
from codeclash.experiments.market_generalization.train import initialize, Scheduler
from codeclash.experiments.market_generalization.protocol import read_json, sha256, day_schedule
from codeclash.experiments.market_social.artifacts import atomic_json
BASE=Path('/opt/marketclash-generalization')
EXP=REPO_DIR/'experiments/2026-11-29-d41-budget-grid-r3'
DATA=Path('/data/marketclash-generalization')

def main():
    all_root=DATA/'grid-r3-all'
    if all_root.exists():raise RuntimeError('A release already exists; initialization is not a resume operation')
    excluded=set()
    for root in [BASE/'grid-r2-all',BASE/'data',BASE/'timing-pilot']:
        registry=root/'private/day-seeds.json'
        if registry.exists():
            excluded.update(s for rounds in read_json(registry).values() for days in rounds.values() for s in days)
        elif (root/'config.json').exists() and (root/'private/seeds.json').exists():
            cfg,secrets=read_json(root/'config.json'),read_json(root/'private/seeds.json')
            for job in cfg['jobs']:
                for r in range(job['rounds']+1):
                    excluded.update(a['seed'] for a in day_schedule(secrets[job['run_id']],r,cfg['development_seed_count'],4))
    for r in range(3):excluded.update(a['seed'] for a in day_schedule('r3-offline-release-only',r,32,4))
    excluded.add(901173)
    excluded.update(a['seed'] for a in day_schedule('generalization-calibration-only-20261128',0,200,4))
    initialize(all_root,read_json(EXP/'configs/design.json'),read_json(REPO_DIR/'docs/plans/code-adaptation-generalization-markets.json'),excluded_seeds=excluded)
    cfg=read_json(all_root/'config.json')
    import subprocess
    cfg['images']['runner']=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}','codeclash/generalization-runner:r3-20261129'],text=True).strip()
    cfg['images']['coordinator']='sha256:a9f2d25808e98d02f0303d366dca10a51a4c731d7ee5d6a1c7939b361ee4f81d'
    cfg['batch_id']='2026-11-29-d41-budget-grid-r3'
    cfg['execution_controls']['editor_root_read_only']=True
    cfg['execution_controls']['disk_workspace_required']=True
    cfg['execution_controls']['container_slots_by_node']={'primary':24,'fourcore':3,'twocore':1}
    cfg['execution_controls']['ramp_after_first_round']=True
    cfg['excluded_seed_count']=len(excluded)
    # Freeze all scripts and configuration needed to reproduce this release.
    for folder in [EXP/'scripts',EXP/'configs']:
        for path in sorted(folder.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                cfg['source_hashes'][str(path.relative_to(REPO_DIR))]=sha256(path)
    atomic_json(all_root/'config.json',cfg)
    scheduler=Scheduler(all_root);scheduler.ensure_initial();scheduler.simulations.shutdown()
    cluster=read_json(EXP/'configs/cluster.json')
    registry,secrets=read_json(all_root/'private/day-seeds.json'),read_json(all_root/'private/seeds.json')
    flat=[s for rs in registry.values() for ss in rs.values() for s in ss]
    assert len(flat)==len(set(flat))==102400 and set(flat).isdisjoint(excluded)
    assert len(cfg['jobs'])==200 and len(set(sum(cluster['assignment'].values(),[])))==200
    for host,ids in cluster['assignment'].items():
        root=(DATA if host=='primary' else BASE)/('grid-r3-'+host)
        root.mkdir();(root/'private').mkdir(mode=0o700)
        atomic_json(root/'private/seeds.json',{i:secrets[i] for i in ids})
        atomic_json(root/'private/day-seeds.json',{i:registry[i] for i in ids})
        for path in (root/'private').iterdir():path.chmod(0o600)
        shard=dict(cfg,jobs=[j for j in cfg['jobs'] if j['run_id'] in ids],cluster_node=host,
            execution=cluster['hosts'][host],day_seed_registry_sha256=sha256(root/'private/day-seeds.json'))
        atomic_json(root/'config.json',shard);shutil.copy2(all_root/'initial.tar.gz',root/'initial.tar.gz')
    atomic_json(all_root/'release-manifest.json',{
        'batch_id':cfg['batch_id'],'config_sha256':sha256(all_root/'config.json'),
        'initial_workspace_sha256':sha256(all_root/'initial.tar.gz'),'images':cfg['images'],
        'sources':cfg['source_hashes'],'jobs':200,'seeds':len(flat),'excluded_seeds':len(excluded),
        'shards':{h:len(ids) for h,ids in cluster['assignment'].items()},
    })
    print(json.dumps(read_json(all_root/'release-manifest.json')))
if __name__=='__main__':main()
