"""Provision explicitly approved, expiring and narrowly restricted batch connections."""
import argparse
import shlex
from pathlib import Path

from deploy_cluster import BASE, HOSTS, KNOWN, put, remote

EXPIRY = '20261202120000Z'


def key(host, name):
    path = BASE + '/' + name
    return remote(host, f"umask 077; test -f {path} || ssh-keygen -q -t ed25519 -N '' "
                  f"-C marketclash-r2-{name} -f {path}; cat {path}.pub").decode().strip()


def authorize(host, entry):
    remote(host, "umask 077; mkdir -p /root/.ssh; "
           "if test -f /root/.ssh/authorized_keys; then "
           "test -f /root/.ssh/authorized_keys.before-marketclash-r2 || "
           "cp -p /root/.ssh/authorized_keys /root/.ssh/authorized_keys.before-marketclash-r2; fi; "
           "cat >> /root/.ssh/authorized_keys", (entry + '\n').encode())


def known(host, target, filename):
    lines = [s for s in Path(KNOWN).read_text().splitlines() if HOSTS[target]['ip'] in s]
    assert lines, 'Use the already verified host key; never accept an unverified replacement'
    put(host, BASE + '/' + filename, '\n'.join(lines) + '\n')


def tunnel(host):
    public = key(host, 'relay_ed25519')
    put('primary', BASE + '/relay_stdio.py', Path(__file__).with_name('relay_stdio.py').read_text())
    authorize('primary', f'from="{HOSTS[host]["ip"]}",expiry-time="{EXPIRY}",restrict,'
              f'command="/usr/bin/python3 {BASE}/relay_stdio.py" ' + public)
    known(host, 'primary', 'relay_known_hosts')
    put(host, BASE + '/relay_client.py', Path(__file__).with_name('relay_client.py').read_text())
    unit = f'''[Unit]
Description=MarketClash batch-only restricted model relay tunnel
After=network-online.target
[Service]
ExecStart=/usr/bin/python3 {BASE}/relay_client.py
Restart=on-failure
RestartSec=10
'''
    put(host, '/etc/systemd/system/marketclash-r2-tunnel.service', unit)
    print(host, remote(host, 'systemctl daemon-reload && systemctl start marketclash-r2-tunnel '
                       '&& systemctl is-active marketclash-r2-tunnel').decode().strip(), flush=True)


def archive():
    public = key('primary', 'archive_ed25519')
    directory = BASE + '/archives-r2-primary'
    remote('fourcore', 'umask 077; mkdir -p ' + shlex.quote(directory))
    authorize('fourcore', f'from="168.144.61.52",expiry-time="{EXPIRY}",restrict,'
              f'command="/usr/bin/rrsync -wo -no-del {directory}" ' + public)
    known('primary', 'fourcore', 'archive_known_hosts')
    print('Archive access: upload-only, fixed directory, no shell or forwarding.', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['all', 'fourcore', 'twocore', 'archive'])
    args = p.parse_args()
    if args.action in ['all', 'fourcore']: tunnel('fourcore')
    if args.action in ['all', 'twocore']: tunnel('twocore')
    if args.action in ['all', 'archive']: archive()
