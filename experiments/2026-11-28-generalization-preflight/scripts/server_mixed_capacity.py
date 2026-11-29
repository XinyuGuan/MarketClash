"""Follow the per-workload probe with a bounded, equally weighted 17-market batch."""

import argparse
import concurrent.futures
import json
import shlex
import subprocess
import tarfile
import time
import uuid
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--known-hosts', required=True)
    args = p.parse_args()
    base = Path(__file__).resolve().parents[1]

    def one(name, host, workers):
        summary = base/'analysis'/f'servers-{name}.json'
        deadline = time.monotonic() + 1500
        while not summary.exists():
            if time.monotonic() > deadline:
                raise TimeoutError('Initial benchmark did not finish')
            time.sleep(2)
        initial = json.loads(summary.read_text())
        assert initial['returncode'] == 0
        remote = initial['settings']['remote']
        ssh = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
               '-o', 'StrictHostKeyChecking=accept-new', '-o', 'UserKnownHostsFile=' + args.known_hosts, host]
        upload = "import sys; from pathlib import Path; Path(sys.argv[1]).write_bytes(sys.stdin.buffer.read())"
        subprocess.run(ssh+[shlex.join(['python3','-c',upload,remote+'/mixed_capacity_probe.py'])],
                       input=(base/'scripts/mixed_capacity_probe.py').read_bytes(), check=True, timeout=40)
        run = """import json,subprocess,sys
from pathlib import Path
p=Path(sys.argv[1]); workers=int(sys.argv[2]); name=sys.argv[3]; out=p/'mixed-output'; out.mkdir()
image=json.loads((p/'output/metadata.json').read_text())['image']['Id']
cmd=['docker','run','--rm','--name',name,'--label','marketclash.preflight=20261128',
     '--network','none','--cpus',str(workers),'--memory','8g','--memory-swap','8g',
     '--pids-limit','1024','-v',str(p)+':/root/input:ro','-v',str(out)+':/root/output',
     image,'python','/root/input/mixed_capacity_probe.py','--arena','/root/input/arena',
     '--markets','/root/input/markets.json','--out','/root/output','--workers',str(workers)]
try:
    code=subprocess.run(cmd,timeout=900).returncode
finally:
    subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
sys.exit(code)
"""
        tag = 'marketclash-capacity-mix-' + uuid.uuid4().hex[:8]
        dest = base/'artifacts'/f'servers-{name}'
        with (dest/'mixed-execution.log').open('w') as log:
            with subprocess.Popen(ssh+[shlex.join(['python3','-c',run,remote,str(workers),tag])],
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True) as proc:
                for line in proc.stdout:
                    log.write(line); log.flush()
                    print(f'[{name}] {line.rstrip()}',flush=True)
                code = proc.wait()
        fetch = """import sys,tarfile
from pathlib import Path
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|gz') as t:
    t.add(Path(sys.argv[1])/'mixed-output',arcname='mixed-output')
"""
        with (dest/'mixed-output.tar.gz').open('wb') as f:
            subprocess.run(ssh+[shlex.join(['python3','-c',fetch,remote])],stdout=f,check=True,timeout=120)
        with tarfile.open(dest/'mixed-output.tar.gz') as archive:
            archive.extractall(dest,filter='data')
        result = json.loads((dest/'mixed-output/mixed.json').read_text())
        result.update({'server':name,'host':host,'returncode':code})
        (base/'analysis'/f'servers-{name}-mixed.json').write_text(json.dumps(result,indent=2)+'\n')
        print(f'[{name}] mixed results archived',flush=True)
        return code

    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(one,'mem16','do-cloud',16),
                   pool.submit(one,'nyc4-standard','do-digitaloccean-programbench-annotation',3)]
        codes = [f.result() for f in futures]
    if any(codes):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
