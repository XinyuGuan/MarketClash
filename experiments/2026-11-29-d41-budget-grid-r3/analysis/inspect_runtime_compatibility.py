"""Read-only audit payload, invoked via SSH stdin; no model calls or mutations."""
import gzip, hashlib, json, subprocess, sys, tarfile
from pathlib import Path
from datetime import datetime, timezone
node=sys.argv[1]
root=Path('/data/marketclash-generalization' if node=='primary' else '/opt/marketclash-generalization')/('grid-r3-'+node)
source=Path('/opt/marketclash-generalization/releases/r3-20261129/source')
cfg=json.loads((root/'config.json').read_text())
mismatches=[p for p,h in cfg['source_hashes'].items() if hashlib.sha256((source/p).read_bytes()).hexdigest()!=h]
with tarfile.open(root/'initial.tar.gz') as archive:
    files=[m.name.lstrip('./') for m in archive if m.isfile() and '.git' not in Path(m.name).parts]
    params=json.loads(archive.extractfile(next(m for m in archive.getmembers() if m.name.endswith('market_params.json'))).read())
phases=list(root.glob('runs/*/rounds/*/players/*/completed.json')); example=None
for p in phases:
    trajectory=p.parent/'trajectory.json.gz'
    if not trajectory.exists(): continue
    tr=json.loads(gzip.decompress(trajectory.read_bytes()));msgs=tr['messages']
    texts='\n'.join(str(m.get('content','')) for m in msgs if m.get('role') in ['system','user'])
    example={'path':str(p.parent),'prompt_says_past_agent_runs_in_logs_edits':'agent runs in `/logs/edits/`' in texts,
        'prompt_says_commands_can_be_installed':"If a command isn't available, you can install it" in texts,
        'prompt_says_examine_game_logic':'Examine game logic' in texts,
        'prompt_explicitly_says_no_engine':'No opponent source, engine source' in texts,
        'prompt_supervision_rule':'Each terminal action includes all child/background processes' in texts}
    break
inspect=subprocess.run(['docker','inspect','mc-r3-coordinator-'+node],capture_output=True,text=True)
coordinator=json.loads(inspect.stdout)[0] if inspect.returncode==0 else None
allowed=('MARKETCLASH_CONTAINER_SLOTS=','MARKETCLASH_MIN_FREE_GIB=','MARKETCLASH_DISK_WORKSPACES=','MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT=')
report={'utc':datetime.now(timezone.utc).isoformat(),'node':node,'source_hashes_checked':len(cfg['source_hashes']),
    'source_mismatches':mismatches,'jobs':len(cfg['jobs']),
    'config':{k:cfg.get(k) for k in ['batch_id','mini_version','steps','decision_timeout','development_seed_count','transport_retries','execution_controls','images']},
    'model':cfg['model'],'agent':cfg['agent'],'initial_workspace_files':files,'visible_market_keys':sorted(params),
    'trusted_market_keys':sorted(cfg['market']),
    'coordinator_execution_env':[e for e in coordinator['Config']['Env'] if e.startswith(allowed)] if coordinator else None,
    'example_actual_prompt':example,'saved_actor_phases':len(phases),
    'queue_halted':json.loads((root/'queue-halted.json').read_text()) if (root/'queue-halted.json').exists() else None}
print(json.dumps(report))
