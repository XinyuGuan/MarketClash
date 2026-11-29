"""Resume a disjoint auxiliary queue while the original executor drains its runs.

Existing runs are never relaunched. As each finishes, its slot becomes available
up to the original total worker count. Every job retains its run-level lock.
"""
import argparse
import json
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from pathlib import Path
from codeclash.experiments.market_generalization.train import Scheduler, event
from codeclash.experiments.market_social.artifacts import exclusive
from minisweagent.models.openrouter_model import OpenRouterModel


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    p.add_argument('--workers',type=int,required=True);p.add_argument('--sim-workers',type=int,required=True)
    p.add_argument('--model-concurrency',type=int,required=True);p.add_argument('--draining',type=Path,required=True)
    p.add_argument('--data-root',type=Path)
    args=p.parse_args()
    if os.environ.get('MARKETCLASH_LOCAL_RELAY'):
        original=OpenRouterModel.__init__
        def initialize(self,**kw):
            original(self,**kw)
            self._api_url='http://127.0.0.1:18089/api/v1/chat/completions'
            self._api_key='ssh-tunnel-only'
        OpenRouterModel.__init__=initialize
    scheduler=Scheduler(args.root,args.sim_workers,args.model_concurrency)
    draining=set(json.loads(args.draining.read_text()))
    pending=[j for j in scheduler.config['jobs'] if j['run_id'] not in draining
             and scheduler.is_pending(j)]
    with exclusive(args.root/'recovery-queue'), ThreadPoolExecutor(args.workers) as pool:
        active={}; failed=[]
        event(args.root,'recovery_queue_started',jobs=len(pending),draining=sorted(draining),total_workers=args.workers)
        while pending or active:
            busy=0
            for run_id in draining:
                state=json.loads((args.root/'runs'/run_id/'status.json').read_text())
                if state['state'] not in ('completed','error'):busy+=1
            while pending and len(active)+busy<args.workers:
                if args.data_root:
                    from codeclash.experiments.market_social.artifacts import atomic_json
                    root_free=shutil.disk_usage(args.root).free
                    data_free=shutil.disk_usage(args.data_root).free
                    separate_disk=os.stat(args.data_root).st_dev!=os.stat('/').st_dev
                    allowed=separate_disk and root_free>=6*1024**3 and data_free>=20*1024**3
                    atomic_json(args.root/'storage/admission.json',{
                        'new_runs_allowed':allowed,'root_free_bytes':root_free,'data_free_bytes':data_free,
                        'root_reserve_bytes':6*1024**3,'data_reserve_bytes':20*1024**3,
                        'data_is_separate_disk':separate_disk,'scope':'new trajectories; existing phases are not interrupted'})
                    if not allowed:break
                job=pending.pop(0)
                active[pool.submit(scheduler.run_job,job)]=job
            if active:
                done,_=wait(active,timeout=5,return_when=FIRST_COMPLETED)
                for future in done:
                    job=active.pop(future)
                    try:
                        future.result()
                    except Exception as error:
                        failed.append(job['run_id'])
                        event(args.root,'queue_run_failed',run_id=job['run_id'],error=str(error))
            else:time.sleep(5)
        event(args.root,'recovery_queue_completed',failed_runs=failed)

if __name__=='__main__':main()
