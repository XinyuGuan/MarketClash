"""Fresh-run queue; ramp after the first complete real development round."""
import argparse, json, os, time
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from pathlib import Path
from codeclash.experiments.market_generalization.train import Scheduler, event, now
from codeclash.experiments.market_generalization.protocol import read_json, sha256
from codeclash.experiments.market_social.artifacts import atomic_json
from codeclash.experiments.market_social.artifacts import exclusive


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--workers',type=int,required=True)
    p.add_argument('--sim-workers',type=int,required=True);a=p.parse_args()
    from minisweagent.models.openrouter_model import OpenRouterModel
    original=OpenRouterModel.__init__
    def initialize(self,**kw):
        original(self,**kw);self._api_url='http://127.0.0.1:18089/api/v1/chat/completions';self._api_key='ssh-tunnel-only'
    OpenRouterModel.__init__=initialize
    scheduler=Scheduler(a.root,a.sim_workers,model_concurrency=a.workers*4)
    scheduler.ensure_initial()
    if list((a.root/'runs').glob('*/status.json')):raise RuntimeError('Release queues start exactly once; no automatic resume')
    jobs=iter(scheduler.config['jobs']); active={};admit=True;ramped=False;first=next(jobs)
    with exclusive(a.root/'queue'),ThreadPoolExecutor(a.workers) as pool:
        active[pool.submit(scheduler.run_job,first)]=first
        event(a.root,'queue_started',workers_initial=1,workers_after_gate=a.workers)
        while active:
            if (a.root/'stop-admission.json').exists():
                admit=False
            completed,_=wait(active,timeout=5,return_when=FIRST_COMPLETED)
            for future in completed:
                job=active.pop(future)
                try:future.result()
                except Exception as error:
                    admit=False
                    atomic_json(a.root/'queue-halted.json',{'utc':now(),'run_id':job['run_id'],'error':str(error)})
                    event(a.root,'queue_run_failed',run_id=job['run_id'],error=str(error))
            gate=a.root/'runs'/first['run_id']/'rounds/01/completed.json'
            if admit and not ramped and gate.exists():
                for actor in ['p0','p1','p2','p3']:
                    phase=gate.parent/'players'/actor;done=read_json(phase/'completed.json')
                    assert done['publication_barrier']['running_processes_except_init']==0
                    assert sha256(phase/'workspace.tar.gz')==done['workspace_sha256']
                assert read_json(gate)['simulation_days']==64
                ramped=True
                atomic_json(a.root/'real-round-gate.json',{'utc':now(),'run_id':first['run_id'],
                    'passed':True,'actors':4,'simulations':64,'workers':a.workers})
                event(a.root,'queue_ramped',workers=a.workers)
            if admit:
                target=a.workers if ramped else 1
                while len(active)<target:
                    job=next(jobs,None)
                    if job is None:break
                    scheduler.check_storage();active[pool.submit(scheduler.run_job,job)]=job
        event(a.root,'queue_finished',halted=not admit)
    scheduler.simulations.shutdown()
if __name__=='__main__':main()
