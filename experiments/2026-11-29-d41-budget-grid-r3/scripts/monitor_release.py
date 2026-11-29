"""Read-only measurements plus a local admission-stop flag before disk exhaustion."""
import argparse, json, shutil, subprocess, time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

def read(p):return json.loads(p.read_text())
def save(p,obj):
    q=p.with_suffix(p.suffix+'.partial');q.write_text(json.dumps(obj,indent=2)+'\n');q.replace(p)
def sample(root, previous=None):
    cfg=read(root/'config.json');rows=[];phase_count=0;cost=0;round_count=0
    for job in cfg['jobs']:
        run=root/'runs'/job['run_id']; state=read(run/'status.json') if (run/'status.json').exists() else {'state':'pending'}
        phases=[read(p) for p in run.glob('rounds/*/players/*/completed.json')]
        rounds=[int(p.parent.name) for p in run.glob('rounds/*/completed.json')]
        phase_count+=len(phases);cost+=sum(p['cost_usd'] for p in phases);round_count+=sum(r>0 for r in rounds)
        rows.append(dict(job,state=state,completed_round=max(rounds,default=-1),completed_actor_phases=len(phases),
                         cost_usd=sum(p['cost_usd'] for p in phases),path=str(run)))
    disks={'data':shutil.disk_usage(root)._asdict(),'root':shutil.disk_usage('/')._asdict()}
    now=time.time();forecast=None
    if previous:
        elapsed=now-previous['epoch'];growth=previous['disk']['data']['free']-disks['data']['free']
        if growth>0 and elapsed>0:forecast=disks['data']['free']/(growth/elapsed)/3600
    result={'utc':datetime.now(timezone.utc).isoformat(),'epoch':now,'node':cfg['cluster_node'],
            'counts':dict(Counter(r['state']['state'] for r in rows)), 'completed_actor_phases':phase_count,
            'completed_development_rounds':round_count,'completed_phase_cost_usd':cost,
            'disk':disks,'recent_disk_fill_hours_if_rate_persists':forecast,'runs':rows,
            'queue_halted':read(root/'queue-halted.json') if (root/'queue-halted.json').exists() else None,
            'real_round_gate':read(root/'real-round-gate.json') if (root/'real-round-gate.json').exists() else None}
    # Early stop only prevents new trajectories. Existing ones retain ample
    # room; the phase-level reserve is a second, stricter barrier.
    reserve={'primary':45,'fourcore':45,'twocore':8}[cfg['cluster_node']]*1024**3
    if disks['data']['free']<reserve or disks['root']['free']<4*1024**3:
        save(root/'stop-admission.json',{'utc':result['utc'],'reason':'disk early warning','disk':disks})
    save(root/'progress.json',result)
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--once',action='store_true');a=p.parse_args();previous=None
    while True:
        result=sample(a.root,previous)
        print(json.dumps({k:result[k] for k in ['utc','counts','completed_actor_phases','completed_development_rounds','disk','recent_disk_fill_hours_if_rate_persists']}),flush=True)
        if a.once:break
        previous=result;time.sleep(60)
if __name__=='__main__':main()
