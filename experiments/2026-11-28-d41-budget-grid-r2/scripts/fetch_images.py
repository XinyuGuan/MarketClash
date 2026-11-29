"""Receive the single frozen deployment artifact through the approved SSH pipe."""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

BASE = Path('/opt/marketclash-generalization')
ssh = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
       '-o', 'IdentitiesOnly=yes', '-o', 'StrictHostKeyChecking=yes',
       '-o', 'UserKnownHostsFile=' + str(BASE / 'relay_known_hosts'),
       '-i', str(BASE / 'relay_ed25519'), 'root@168.144.61.52']
proc = subprocess.Popen(ssh, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
proc.stdin.write(b'GET /artifacts/frozen-images.tar HTTP/1.0\r\nConnection: close\r\n\r\n')
proc.stdin.close()
status = proc.stdout.readline()
assert b' 200 ' in status, status
headers = {}
while True:
    line = proc.stdout.readline()
    if line in [b'\r\n', b'\n']: break
    if not line: raise RuntimeError('Truncated artifact response headers')
    k,v=line.decode().split(':',1); headers[k.lower()]=v.strip()
target = BASE / 'frozen-images.tar'
with target.open('wb') as dest:
    shutil.copyfileobj(proc.stdout, dest, 1024*1024)
assert proc.wait() == 0, proc.stderr.read().decode()
assert target.stat().st_size == int(headers['content-length'])
with target.open('rb') as source:
    digest = hashlib.sha256()
    for chunk in iter(lambda: source.read(1024*1024), b''): digest.update(chunk)
assert digest.hexdigest() == sys.argv[1], 'Deployment image checksum mismatch'
subprocess.run(['docker','load','-i',str(target)],check=True)
print('Frozen images received directly from primary and checksum-verified.',flush=True)
