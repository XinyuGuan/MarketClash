"""Run bounded reference-policy benchmarks on the two accessible user-owned servers.

Only the enumerated runtime files, public baselines, and market parameters are sent.
No credentials, model calls, repository checkout, or existing service changes.
"""

import argparse
import concurrent.futures
import json
import shlex
import subprocess
import tarfile
import uuid
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--known-hosts', required=True)
    args = parser.parse_args()
    base = Path(__file__).resolve().parents[1]
    servers = [
        ('mem16', 'do-cloud', 16, 16, [1, 4, 8, 16]),
        ('nyc4-standard', 'do-digitaloccean-programbench-annotation', 3, 12, [1, 2, 3]),
    ]

    def one(config):
        name, host, cpus, days, workers = config
        tag = 'marketclash-capacity-20261128-' + uuid.uuid4().hex[:8]
        remote = '/tmp/' + tag
        ssh = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
               '-o', 'StrictHostKeyChecking=accept-new',
               '-o', 'UserKnownHostsFile=' + args.known_hosts, host]
        setup = """import os,tarfile,sys
from pathlib import Path
p=Path(sys.argv[1]); p.mkdir(mode=0o700)
with tarfile.open(fileobj=sys.stdin.buffer,mode='r|gz') as t:
    t.extractall(p,filter='data')
"""
        subprocess.run(ssh + [shlex.join(['python3', '-c', setup, remote])],
                       input=(base/'artifacts/server-input.tar.gz').read_bytes(), check=True, timeout=40)
        settings = {'remote': remote, 'name': tag, 'cpus': cpus, 'days': days, 'workers': workers}
        run = """import json,subprocess,sys
from pathlib import Path
s=json.loads(sys.argv[1]); p=Path(s['remote']); out=p/'output'; out.mkdir()
image='python:3.11-slim'
if subprocess.run(['docker','image','inspect',image],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
    subprocess.run(['docker','pull',image],check=True,timeout=240)
meta={'settings':s,'image':json.loads(subprocess.check_output(['docker','image','inspect',image]))[0]}
(out/'metadata.json').write_text(json.dumps(meta,indent=2)+'\\n')
cmd=['docker','run','--rm','--name',s['name'],'--label','marketclash.preflight=20261128',
     '--network','none','--cpus',str(s['cpus']),'--memory','8g','--memory-swap','8g',
     '--pids-limit','1024','-v',str(p)+':/root/input:ro','-v',str(out)+':/root/output',
     image,'python','/root/input/capacity_probe.py','--arena','/root/input/arena',
     '--out','/root/output','--markets','/root/input/markets.json','--days',str(s['days']),
     '--workload','S5:2','--workload','S7:2','--workload','S5:10','--workers',*[str(w) for w in s['workers']]]
try:
    code=subprocess.run(cmd,timeout=1500).returncode
finally:
    subprocess.run(['docker','rm','-f',s['name']],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
sys.exit(code)
"""
        destination = base/'artifacts'/f'servers-{name}'
        destination.mkdir(exist_ok=False)
        command = ssh + [shlex.join(['python3', '-c', run, json.dumps(settings)])]
        with (destination/'execution.log').open('w') as log:
            with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as proc:
                for line in proc.stdout:
                    log.write(line); log.flush()
                    print(f'[{name}] {line.rstrip()}', flush=True)
                code = proc.wait()
        fetch = """import tarfile,sys
from pathlib import Path
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|gz') as t:
    t.add(Path(sys.argv[1])/'output',arcname='output')
"""
        with (destination/'output.tar.gz').open('wb') as stream:
            subprocess.run(ssh + [shlex.join(['python3', '-c', fetch, remote])],
                           stdout=stream, check=True, timeout=120)
        with tarfile.open(destination/'output.tar.gz') as archive:
            # Our own generated archive; reject unsafe member paths explicitly.
            for member in archive.getmembers():
                path = Path(member.name)
                if path.is_absolute() or '..' in path.parts or member.issym() or member.islnk():
                    raise ValueError('Unsafe output archive member')
            archive.extractall(destination, filter='data')
        capacity = json.loads((destination/'output/analysis/capacity.json').read_text())
        capacity.update({'server': name, 'host': host, 'returncode': code, 'settings': settings})
        (base/'analysis'/f'servers-{name}.json').write_text(json.dumps(capacity, indent=2)+'\n')
        print(f'[{name}] archived {len(capacity["rows"])} rows; returncode={code}', flush=True)
        return name, code

    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        results = list(pool.map(one, servers))
    if any(code for _, code in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
