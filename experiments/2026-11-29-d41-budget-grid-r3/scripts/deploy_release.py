"""Stage an isolated release without touching the retired batch or credentials."""
import argparse, io, json, shlex, subprocess, sys, tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'experiments/2026-11-28-d41-budget-grid-r2/scripts'))
from deploy_cluster import remote, put, HOSTS, SSH, BASE
REL='experiments/2026-11-29-d41-budget-grid-r3'
SOURCE=BASE+'/releases/r3-20261129/source'
COORD='sha256:a9f2d25808e98d02f0303d366dca10a51a4c731d7ee5d6a1c7939b361ee4f81d'
RUNNER='codeclash/generalization-runner:r3-20261129'
OLD_RUNNER='sha256:58f3cb2f14d38cd937ebbc814a4a16bae0eb0987d6cc887803f5d25767523841'
def data_root(host):return ('/data/marketclash-generalization' if host=='primary' else BASE)+'/grid-r3-'+host
def scratch(host):return ('/data/marketclash-generalization' if host=='primary' else BASE)+'/tmp-r3'
def coordinator(host,argv,*,name=None,slots=None):
    args=['docker','run','--rm','--network','host','-v',BASE+':'+BASE,'-v','/var/run/docker.sock:/var/run/docker.sock',
          '-v',SOURCE+':'+SOURCE+':ro','-w',SOURCE,'-e','PYTHONPATH='+SOURCE,'-e','PYTHONUNBUFFERED=1',
          '-e','PYTHONDONTWRITEBYTECODE=1','-e','OPENROUTER_API_KEY=ssh-tunnel-only',
          '-e','MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT=2','-e','MARKETCLASH_LOCAL_RELAY=1',
          '-e','MARKETCLASH_DISK_WORKSPACES=1','-e','TMPDIR='+scratch(host),
          '-e','MARKETCLASH_CONTAINER_SLOTS='+str(slots or {'primary':24,'fourcore':3,'twocore':1}[host]),
          '-e','MARKETCLASH_MIN_FREE_GIB='+str({'primary':30,'fourcore':30,'twocore':6}[host])]
    if host=='primary':args+=['-v','/data:/data']
    if name:args+=['--name',name]
    return shlex.join(args+[COORD,'python',*argv])
def stage(host):
    if remote(host, 'test ! -f '+BASE+'/releases/r3-20261129/FROZEN && echo staging').strip() != b'staging':
        raise RuntimeError('Release is frozen; staging is forbidden')
    buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode='w:gz') as archive:
        for name in ['codeclash','configs/mini','pyproject.toml','uv.lock','README.md','LICENSE',
            'docs/plans/code-adaptation-generalization-markets.json',
            'docs/plans/code-adaptation-generalization-design.json',REL,'tests']:
            archive.add(ROOT/name,arcname=name,filter=lambda m:None if '__pycache__' in m.name or '/analysis/' in m.name else m)
    remote(host,f'mkdir -p {SOURCE} {scratch(host)}; tar -xzf - -C {SOURCE}',buf.getvalue())
    if host != 'primary':
        print(host, 'source staged; use the primary-built runner image', flush=True)
        return
    context=BASE+'/releases/r3-20261129/runner-build'
    remote(host,'mkdir -p '+context)
    put(host,context+'/Dockerfile',f'FROM {OLD_RUNNER}\nCOPY evaluate_batch.py /engine/evaluate_batch.py\nRUN chmod 600 /engine/evaluate_batch.py\n')
    put(host,context+'/evaluate_batch.py',(ROOT/'codeclash/experiments/market_generalization/evaluate_batch.py').read_bytes())
    print(host,remote(host,f'docker build --network none -q -t {RUNNER} {context}').decode().strip(),flush=True)
def gate(host,attempt,days):
    root=('/data/marketclash-generalization' if host=='primary' else BASE)+f'/release-gate-r3-{attempt}'
    argv=[REL+'/scripts/release_gate.py','--root',root,'--runner',RUNNER,'--days',str(days)]
    if host!='primary':argv+=['--skip-pipeline']
    command=coordinator(host,argv,name='mc-r3-gate-'+host,slots={'primary':12,'fourcore':3,'twocore':1}[host])
    result=subprocess.run([*SSH,HOSTS[host]['ssh'],command],capture_output=True,text=True)
    log=ROOT/REL/'analysis'/f'gate-{host}-{attempt}.log';log.write_text(result.stdout+'\n'+result.stderr)
    print(host,'gate exit',result.returncode,'log',log,flush=True)
    if result.returncode:print((result.stdout+'\n'+result.stderr)[-4500:],flush=True)
    result.check_returncode()
    (ROOT/REL/'analysis'/f'gate-{host}-{attempt}.json').write_bytes(remote(host,'cat '+root+'/release-gate.json'))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['stage','gate']);p.add_argument('--host',required=True,choices=HOSTS)
    p.add_argument('--attempt',default='first');p.add_argument('--days',type=int,default=32);a=p.parse_args()
    if a.action=='stage':stage(a.host)
    else:gate(a.host,a.attempt,a.days)
