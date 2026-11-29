"""Preserve paused r2 editor/simulator data, then remove only those containers."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'experiments/2026-11-28-d41-budget-grid-r2/scripts'))
from deploy_cluster import remote

CODE = r'''
import gzip,hashlib,json,shutil,subprocess,tempfile
from pathlib import Path
from datetime import datetime,timezone
node='NODE'
base=Path('/data/marketclash-generalization' if node=='primary' else '/opt/marketclash-generalization')/'retired-r2-containers'
base.mkdir(parents=True,exist_ok=True,mode=0o700)
records=[]
ids=subprocess.check_output(['docker','ps','-q','--filter','label=marketclash.experiment=generalization'],text=True).split()
for cid in ids:
 info=json.loads(subprocess.check_output(['docker','inspect',cid]))[0]
 if not info['State']['Paused']:raise RuntimeError('Old container is not paused: '+cid)
 directory=base/cid;directory.mkdir(mode=0o700,exist_ok=True)
 rec={'id':info['Id'],'name':info['Name'],'image':info['Image'],'mounts':info['Mounts'],'state':info['State'],'archives':[]}
 names=['input','output'] if info['Name'].startswith('/mc-gen-sim-') else ['workspace']
 for name in names:
  target=directory/(name+'.tar.gz');partial=target.with_suffix('.partial')
  with tempfile.TemporaryFile() as errors:
   proc=subprocess.Popen(['docker','cp',cid+':/'+name+'/.','-'],stdout=subprocess.PIPE,stderr=errors)
   with gzip.open(partial,'wb',compresslevel=1) as out:shutil.copyfileobj(proc.stdout,out)
   proc.stdout.close();status=proc.wait();errors.seek(0)
   if status:raise RuntimeError('Copy failed: '+errors.read().decode())
  # Read the gzip stream to EOF, verifying CRC before deleting its container.
  with gzip.open(partial,'rb') as source:
   for block in iter(lambda:source.read(1024*1024),b''):pass
  digest=hashlib.sha256()
  with partial.open('rb') as source:
   for block in iter(lambda:source.read(1024*1024),b''):digest.update(block)
  partial.replace(target)
  rec['archives'].append({'path':str(target),'bytes':target.stat().st_size,'sha256':digest.hexdigest()})
 rec['verified_utc']=datetime.now(timezone.utc).isoformat()
 (directory/'receipt.json').write_text(json.dumps(rec,indent=2))
 subprocess.run(['docker','rm','-f',cid],check=True,capture_output=True)
 rec['container_removed_after_verified_copy']=True
 (directory/'receipt.json').write_text(json.dumps(rec,indent=2))
 records.append(rec)
coordinator={'primary':None,'fourcore':'mc-r2-coordinator-fourcore-recovery','twocore':'mc-r2-coordinator-twocore'}[node]
if coordinator:
 proc=subprocess.run(['docker','inspect',coordinator],capture_output=True,text=True)
 if proc.returncode==0:
  info=json.loads(proc.stdout)[0]
  if not info['State']['Paused']:raise RuntimeError('Old coordinator not paused')
  (base/'coordinator.json').write_text(json.dumps({'id':info['Id'],'name':info['Name'],'state':info['State'],'mounts':info['Mounts']}))
  subprocess.run(['docker','rm','-f',coordinator],check=True,capture_output=True)
out={'node':node,'utc':datetime.now(timezone.utc).isoformat(),'records':records,'run_directories_deleted':False}
(base/'preservation.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out))
'''


def preserve(node):
    record = json.loads(remote(node, 'python3 -', CODE.replace('NODE', node).encode()))
    target = ROOT / f'experiments/2026-11-29-d41-budget-grid-r3/analysis/retired-{node}.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'node': node, 'containers_preserved': len(record['records'])}), flush=True)


if __name__ == '__main__':
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(preserve, ['primary', 'fourcore', 'twocore']))
