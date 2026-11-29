
import sys,json,subprocess
from pathlib import Path
from datetime import datetime,timezone
node=sys.argv[1]
root=Path('/data/marketclash-generalization' if node=='primary' else '/opt/marketclash-generalization')/('grid-r3-'+node)
report={'node':node,'utc':datetime.now(timezone.utc).isoformat(),'reason':'User requested immediate stop after compatibility audit','actions':[]}
(root/'stop-admission.json').write_text(json.dumps(report)+'\n')
def call(args):
 p=subprocess.run(args,capture_output=True,text=True,timeout=25)
 return {'command':args,'returncode':p.returncode,'stdout':p.stdout[-2000:],'stderr':p.stderr[-2000:]}
if node=='primary':
 report['actions'].append(call(['systemctl','stop','marketclash-r3-relay.service']))
 report['actions'].append(call(['systemctl','stop','marketclash-r2-relay.service']))
ids=subprocess.check_output(['docker','ps','-q'],text=True).split()
selected=[]
if ids:
 for obj in json.loads(subprocess.check_output(['docker','inspect',*ids],text=True)):
  name=obj['Name'].lstrip('/')
  labels=obj['Config'].get('Labels') or {}
  if name.startswith('mc-r3-') or labels.get('marketclash.experiment')=='generalization':
   selected.append({'id':obj['Id'],'name':name,'state':obj['State'],'mounts':obj['Mounts']})
report['containers_before']=selected
for obj in selected:
 if not obj['state']['Paused']:
  report['actions'].append(call(['docker','pause',obj['id']]))
report['actions'].append(call(['systemctl','stop','marketclash-r3-'+node+'.service']))
report['actions'].append(call(['systemctl','stop','marketclash-r3-monitor-'+node+'.service']))
# Preserve frozen containers and mounted workspaces; do not unpause, remove or restart them.
remaining=[]
ids=subprocess.check_output(['docker','ps','-q'],text=True).split()
if ids:
 for obj in json.loads(subprocess.check_output(['docker','inspect',*ids],text=True)):
  labels=obj['Config'].get('Labels') or {}
  if obj['Name'].lstrip('/').startswith('mc-r3-') or labels.get('marketclash.experiment')=='generalization':
   remaining.append({'id':obj['Id'],'name':obj['Name'],'running':obj['State']['Running'],'paused':obj['State']['Paused']})
report['containers_after']=remaining
report['unpaused_training_containers']=sum(o['running'] and not o['paused'] for o in remaining)
units=['marketclash-r3-'+node+'.service','marketclash-r3-monitor-'+node+'.service']
if node=='primary':units+=['marketclash-r3-relay.service','marketclash-r2-relay.service']
report['services']={u:call(['systemctl','is-active',u])['stdout'].strip() for u in units}
(root/'operator-stop-20261129.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
