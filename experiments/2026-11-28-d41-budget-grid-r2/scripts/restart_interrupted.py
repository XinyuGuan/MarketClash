"""Discard exactly the three interrupted/resumed attempts at the user's request.

Runs on an auxiliary node. Stop only their coordinator and owned containers,
retain a small accounting/deletion receipt, delete the run directories, and
restart the existing formal queue from the original initial archive and seeds.
"""
import argparse
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

BASE=Path('/opt/marketclash-generalization')
TARGETS={
    'fourcore':['budget-D41-k4-r20-t20-rep00','budget-D41-k4-r10-t20-rep00'],
    'twocore':['budget-D41-k4-r5-t25-rep00'],
}

def command(args):
    return subprocess.check_output(args, text=True).strip()

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def children(pid):
    parents={}
    for p in Path('/proc').glob('[0-9]*'):
        try:parents[int(p.name)]=int((p/'stat').read_text().rsplit(')',1)[1].split()[1])
        except (OSError,ValueError,IndexError):pass
    found={pid}
    while True:
        new={p for p,pp in parents.items() if pp in found}-found
        if not new:return found
        found.update(new)

def main(node):
    root=BASE/f'grid-r2-{node}'
    targets=set(TARGETS[node])
    service=f'marketclash-r2-{node}'+('-recovery' if node=='fourcore' else '')
    coordinator=f'mc-r2-coordinator-{node}'+('-recovery' if node=='fourcore' else '')
    receipt_path=root/'restarts'/'discard-resumed-attempts-20261128.json'
    if receipt_path.exists():
        raise RuntimeError('This reset already has a receipt; refusing to discard a new attempt')
    excluded=set(json.loads((root/'draining-runs.json').read_text())) if node=='fourcore' else set()
    def validate_scope():
        active={p.parent.name for p in root.glob('runs/*/status.json')
                if json.loads(p.read_text())['state'] not in ('completed','error','pending')}
        assert active-excluded<=targets, ('Coordinator has unrelated active runs',active-excluded-targets)
        for rid in targets:
            run=root/'runs'/rid
            assert run.is_dir() and not run.is_symlink()
            assert not (run/'completed.json').exists(), 'Completed unexpectedly; inspect before resetting'
    validate_scope()
    info=json.loads(command(['docker','inspect',coordinator]))[0]
    pid=info['State']['Pid']
    paused=False
    try:
        command(['docker','kill','--signal=STOP',coordinator]);paused=True
        validate_scope()
        workers=set()
        for child in children(pid):
            try:args=(Path('/proc')/str(child)/'cmdline').read_bytes().decode().split('\0')
            except (OSError,UnicodeError):continue
            if args and Path(args[0]).name=='docker' and 'run' in args and '--name' in args:
                name=args[args.index('--name')+1]
                assert name.startswith('mc-gen-sim-'), name
                workers.add(name)
        for rid in targets:
            for path in (root/'runs'/rid).glob('rounds/*/players/*/started.json'):
                resumed=path.parent/'resumed.json'
                workers.add(json.loads((resumed if resumed.exists() else path).read_text())['container_id'])
        live_workers=[]
        for worker in sorted(workers):
            result=subprocess.run(['docker','inspect',worker],capture_output=True,text=True)
            if result.returncode:continue
            details=json.loads(result.stdout)[0]
            assert details['Config']['Labels'].get('marketclash.experiment')=='generalization'
            live_workers.append(worker)
        command(['docker','rm','-f',coordinator]);paused=False
        command(['systemctl','stop',service])
        for worker in live_workers:
            subprocess.run(['docker','rm','-f',worker],capture_output=True,check=True)
        assert not Path('/proc',str(pid)).exists(), 'Old coordinator still exists'
        receipt={'utc':datetime.now(timezone.utc).isoformat(),'node':node,
                 'reason':'User explicitly rejected continuation and requested deletion and fresh whole-trajectory runs.',
                 'old_attempts_excluded_from_formal_results':True,'service':service,
                 'stopped_worker_containers':live_workers,'initial_sha256':sha(root/'initial.tar.gz'),
                 'seed_registry_sha256':sha(root/'private/day-seeds.json'),'runs':[]}
        lock_files=[]
        try:
            for rid in sorted(targets):
                run=root/'runs'/rid
                lock=(run/'.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);lock_files.append(lock)
                requests=[]
                for path in run.glob('rounds/*/players/*/requests.jsonl'):
                    for line in path.read_text().splitlines():
                        try:requests.append(json.loads(line))
                        except json.JSONDecodeError:pass
                receipt['runs'].append({'run_id':rid,'previous_status':json.loads((run/'status.json').read_text()),
                    'discarded_completed_edits':len(list(run.glob('rounds/*/players/*/completed.json'))),
                    'discarded_http_attempts':len(requests),
                    'discarded_recorded_cost_usd':sum(x.get('usage',{}).get('cost',0) for x in requests)})
            receipt_path.parent.mkdir(exist_ok=True)
            receipt_path.write_text(json.dumps(receipt,indent=2)+'\n')
            for rid in sorted(targets):
                run=root/'runs'/rid
                assert run.parent==root/'runs' and run.name in targets
                shutil.rmtree(run)
                run.mkdir()
                (run/'restart.json').write_text(json.dumps({'fresh_attempt':True,'reset_utc':receipt['utc'],
                    'receipt':str(receipt_path),'initial_sha256':receipt['initial_sha256'],
                    'seed_registry_sha256':receipt['seed_registry_sha256']},indent=2)+'\n')
            receipt['old_run_directories_deleted']=True
            receipt_path.write_text(json.dumps(receipt,indent=2)+'\n')
        finally:
            for lock in lock_files:lock.close()
        command(['systemctl','start',service])
        receipt['restarted_service_state']=command(['systemctl','is-active',service])
        receipt_path.write_text(json.dumps(receipt,indent=2)+'\n')
        print(json.dumps(receipt),flush=True)
    finally:
        if paused:subprocess.run(['docker','kill','--signal=CONT',coordinator],capture_output=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--node',choices=list(TARGETS),required=True)
    main(p.parse_args().node)
