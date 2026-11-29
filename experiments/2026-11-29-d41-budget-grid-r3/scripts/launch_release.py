"""Launch the authorized, validated and frozen 200-run release exactly once."""
import argparse, hashlib, json, shlex
from pathlib import Path
from deploy_release import BASE, SOURCE, REL, ROOT, remote, put, data_root, coordinator

def service(host,name,command,extra=''):
    unit=f'''[Unit]
Description=MarketClash R3 {name}
After=docker.service network-online.target
[Service]
Type=simple
WorkingDirectory={SOURCE}
Environment=PYTHONUNBUFFERED=1
{extra}
ExecStart={command}
Restart=no
KillMode=process
StandardOutput=append:{BASE}/{name}.log
StandardError=append:{BASE}/{name}.log
'''
    put(host,'/etc/systemd/system/'+name+'.service',unit)
    return remote(host,'systemctl daemon-reload && systemctl start '+name+' && systemctl is-active '+name).decode().strip()

def initialize_and_distribute():
    for host in ['primary','fourcore','twocore']:
        gate=ROOT/REL/'analysis'/('gate-primary-third.json' if host=='primary' else f'gate-{host}-release.json')
        assert json.loads(gate.read_text())['passed']
    raw=remote('primary',coordinator('primary',[REL+'/scripts/initialize_release.py']))
    (ROOT/REL/'analysis/initialize.log').write_bytes(raw)
    manifest=json.loads(remote('primary','cat /data/marketclash-generalization/grid-r3-all/release-manifest.json'))
    (ROOT/REL/'configs/release-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    # Do not include this generated manifest in the pre-existing source hashes.
    for host in ['fourcore','twocore']:
        packed=remote('primary','tar -czf - -C '+BASE+' grid-r3-'+host)
        remote(host,'test ! -e '+data_root(host)+' && umask 077 && tar -xzf - -C '+BASE,packed)
    for host in ['primary','fourcore','twocore']:
        runner=remote(host,"docker image inspect codeclash/generalization-runner:r3-20261129 --format '{{.Id}}'").decode().strip()
        assert runner==manifest['images']['runner'],(host,runner)
        actual=remote(host,'sha256sum '+data_root(host)+'/initial.tar.gz').decode().split()[0]
        assert actual==manifest['initial_workspace_sha256']
        # Scheduler validates the release source hash before accepting any job.
        check='from pathlib import Path; from codeclash.experiments.market_generalization.train import Scheduler; s=Scheduler(Path('+repr(data_root(host))+')); s.simulations.shutdown(); print("frozen source verified")'
        print(host,remote(host,coordinator(host,['-c',check])).decode().strip(),flush=True)
        put(host,BASE+'/releases/r3-20261129/FROZEN',json.dumps(manifest))
    print(json.dumps({'frozen':True,'shards':manifest['shards'],'runner':runner}),flush=True)

def start():
    for host in ['primary','fourcore','twocore']:
        assert remote(host,'test -f '+BASE+'/releases/r3-20261129/FROZEN && echo frozen').strip()==b'frozen'
        assert remote(host,'test ! -e '+data_root(host)+'/events.jsonl && echo fresh').strip()==b'fresh'
    remote('primary','systemctl stop marketclash-r2-relay')
    print('relay',service('primary','marketclash-r3-relay',BASE+'/venv/bin/python '+SOURCE+'/'+REL+'/scripts/relay.py',
                         'EnvironmentFile='+BASE+'/credentials.env'),flush=True)
    for host in ['primary','fourcore','twocore']:
        health=remote(host,"python3 -c \"import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:18089/health',timeout=10).status)\"").strip()
        assert health==b'200',(host,health)
        monitor='python3 '+SOURCE+'/'+REL+'/scripts/monitor_release.py --root '+data_root(host)
        print(host,'monitor',service(host,'marketclash-r3-monitor-'+host,monitor),flush=True)
        args=[REL+'/scripts/run_release.py','--root',data_root(host),'--workers',str({'primary':12,'fourcore':6,'twocore':1}[host]),
              '--sim-workers',str({'primary':8,'fourcore':2,'twocore':1}[host])]
        command=coordinator(host,args,name='mc-r3-coordinator-'+host)
        put(host,BASE+'/releases/r3-20261129/start-'+host+'.sh','#!/bin/sh\nset -eu\nexec '+command+'\n')
        print(host,'training',service(host,'marketclash-r3-'+host,'/bin/sh '+BASE+'/releases/r3-20261129/start-'+host+'.sh'),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['initialize','start']);a=p.parse_args()
    if a.action=='initialize':initialize_and_distribute()
    else:start()
