"""Read cluster logs and refresh local progress tables; never run models or simulations."""
import json
import collections
from concurrent.futures import ThreadPoolExecutor

from deploy_cluster import EXP, HOSTS, remote
from render_progress import write_progress

SCRIPT = r'''
import collections, json, os, shutil, statistics, subprocess
from pathlib import Path
from datetime import datetime, timezone
root=Path('/opt/marketclash-generalization/grid-r2-NODE')
config=json.loads((root/'config.json').read_text())
discarded=[]
for p in (root/'restarts').glob('*.json'):
 receipt=json.loads(p.read_text())
 if receipt.get('old_run_directories_deleted'): discarded.extend(receipt.get('runs',[]))
resets={}
for p in root.glob('runs/*/restart.json'):
 resets[p.parent.name]=json.loads(p.read_text())
starts={}
for line in (root/'events.jsonl').read_text().splitlines():
 try: e=json.loads(line)
 except json.JSONDecodeError: continue
 rid=e.get('run_id')
 if e.get('event')=='competition_started' and e.get('round')==0:
  if e['utc']>=resets.get(rid,{}).get('reset_utc',''):
   starts.setdefault(rid,e['utc'])
records=[]; edits=[]; requests=[]; competitions=[]
for job in config['jobs']:
 run=root/'runs'/job['run_id']
 state=json.loads((run/'status.json').read_text()) if (run/'status.json').exists() else {'state':'pending'}
 run_edits=[]; run_requests=[]; run_competitions=[]; missing=[]
 for p in run.glob('rounds/*/players/*/completed.json'):
  run_edits.append(json.loads(p.read_text()))
  archive=p.parent/'workspace.tar.gz'
  if not archive.is_file() or archive.stat().st_size==0: missing.append(str(archive))
 for p in run.glob('rounds/*/completed.json'):
  run_competitions.append(json.loads(p.read_text()))
 for p in run.glob('rounds/*/players/*/requests.jsonl'):
  for line in p.read_text().splitlines():
   try: run_requests.append(json.loads(line))
   except json.JSONDecodeError: pass
 rounds=[int(p.name) for p in (run/'rounds').glob('*') if p.is_dir() and p.name.isdigit()]
 current=state.get('round',max(rounds,default=0)) if state['state']!='pending' else None
 if state['state']=='completed': current=job['rounds']
 feedback=run/'rounds'/f'{current:02d}'/'feedback/p0' if current is not None else None
 times=[x.get('utc') for x in run_requests]+[x.get('completed_utc') for x in run_edits+run_competitions]
 times += [state.get('updated_utc'),state.get('completed_utc'),state.get('started_utc'),starts.get(job['run_id'])]
 restart=resets.get(job['run_id'])
 record={**state,'run_id':job['run_id'],'node':'NODE','round':current,
  'round_limit':job['rounds'],'turn_cap':job['step_limit'],'repeat':job['repeat'],
  'repeat_number':job['repeat']+1,'model':config['model']['model_name'],'agents':4,
  'started_utc':starts.get(job['run_id'],state.get('started_utc')),
  'last_activity_utc':max((x for x in times if x),default=None),
  'completed_rounds':sum(x['round']>0 for x in run_competitions),
  'completed_edits':len(run_edits),'planned_edits':4*job['rounds'],
  'current_simulations_written':len(list(feedback.glob('day*-seat*.json.gz'))) if feedback else 0,
  'simulations_per_round':config['development_seed_count']*2,
  'http_attempts':len(run_requests),'http_errors':sum('error_type' in x for x in run_requests),
  'cost_usd':sum(x.get('usage',{}).get('cost',0) for x in run_requests),
  'input_tokens':sum(x.get('usage',{}).get('prompt_tokens',0) for x in run_requests),
  'output_tokens':sum(x.get('usage',{}).get('completion_tokens',0) for x in run_requests),
  'restarted_from_scratch':bool(restart),'reset_utc':restart.get('reset_utc') if restart else None,
  'discarded_attempt_cost_usd':sum(x.get('discarded_recorded_cost_usd',0) for x in discarded if x['run_id']==job['run_id']),
  'archived':(run/'archive_receipt.json').exists(),'missing_snapshots':missing,
  'artifact_path':str(run)}
 records.append(record);edits.extend(run_edits);requests.extend(run_requests);competitions.extend(run_competitions)
mem={}
for line in Path('/proc/meminfo').read_text().splitlines():
 k,v=line.split(':',1)
 if k in ['MemTotal','MemAvailable']: mem[k]=int(v.strip().split()[0])*1024
out={'utc':datetime.now(timezone.utc).isoformat(),'node':'NODE','jobs':len(config['jobs']),
 'services':{n:subprocess.run(['systemctl','is-active',n],capture_output=True,text=True).stdout.strip()
             for n in ['marketclash-r2-NODE','marketclash-r2-NODE-recovery','marketclash-r2-tunnel','marketclash-r2-archive']},
 'states':dict(collections.Counter(x['state'] for x in records)),
 'active':[x for x in records if x['state'] not in ['pending','completed']],'runs':records,
 'completed_edits':len(edits),'completed_competitions':len(competitions),
 'http_attempts':len(requests),'http_errors':dict(collections.Counter(x['error_type'] for x in requests if 'error_type' in x)),
 'cost_usd':sum(x.get('usage',{}).get('cost',0) for x in requests),
 'discarded_attempt_cost_usd':sum(x.get('discarded_recorded_cost_usd',0) for x in discarded),
 'discarded_attempt_http_requests':sum(x.get('discarded_http_attempts',0) for x in discarded),
 'input_tokens':sum(x.get('usage',{}).get('prompt_tokens',0) for x in requests),
 'output_tokens':sum(x.get('usage',{}).get('completion_tokens',0) for x in requests),
 'mean_http_seconds':statistics.fmean(x['seconds'] for x in requests) if requests else None,
 'memory':mem,'loadavg':os.getloadavg(),'disk_free_bytes':shutil.disk_usage(root).free,
 'data_disk':{'path':'/data','total_bytes':shutil.disk_usage('/data').total,'free_bytes':shutil.disk_usage('/data').free} if os.path.ismount('/data') else None,
 'storage':json.loads((root/'storage/latest.json').read_text()) if (root/'storage/latest.json').exists() else None,
 'data_storage':json.loads((root/'storage-data/latest.json').read_text()) if (root/'storage-data/latest.json').exists() else None,
 'storage_admission':json.loads((root/'storage/admission.json').read_text()) if (root/'storage/admission.json').exists() else None,
 'archived_runs':sum(x['archived'] for x in records)}
print(json.dumps(out))
'''


def fetch(host):
    return json.loads(remote(host, 'python3 -', SCRIPT.replace('NODE',host).encode()))


def collect():
    with ThreadPoolExecutor(3) as pool:
        results=list(pool.map(fetch,HOSTS))
    audit_path=EXP/'analysis/run-validity-20261129.json'
    if audit_path.exists():
        audit=json.loads(audit_path.read_text())['runs']
        for node in results:
            for run in node['runs']:
                finding=audit.get(run['run_id'])
                if not finding or run.get('reset_utc')!=finding.get('attempt_reset_utc'):
                    continue
                run['execution_state']=run['state']
                run['audit']=finding
                if finding.get('invalid_infrastructure'):
                    run['state']='invalid'
                    run['error']=finding['reason']
            node['states']=dict(collections.Counter(r['state'] for r in node['runs']))
            node['active']=[r for r in node['runs'] if r['state'] in ('running','editing','competing','error')]
    return {'nodes':results,'total_jobs':sum(r['jobs'] for r in results),
            'http_attempts':sum(r['http_attempts'] for r in results),
            'completed_edits':sum(r['completed_edits'] for r in results),
            'completed_runs':sum(r['states'].get('completed',0) for r in results),
            'cost_usd':sum(r['cost_usd'] for r in results),
            'discarded_attempt_cost_usd':sum(r['discarded_attempt_cost_usd'] for r in results),
            'total_recorded_cost_usd':sum(r['cost_usd']+r['discarded_attempt_cost_usd'] for r in results)}


if __name__ == '__main__':
    snapshot=collect()
    write_progress(snapshot, EXP)
    print(json.dumps({'updated_utc':snapshot['updated_utc'],
                     **{k:v for k,v in snapshot.items() if k not in ('nodes','updated_utc','version','planned_edits')},
                     'progress_table':str(EXP/'progress/README.md'),
                     'all_runs_table':str(EXP/'progress/runs.md')},indent=2))
