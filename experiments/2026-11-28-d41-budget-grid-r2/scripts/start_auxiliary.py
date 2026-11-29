"""Copy exact images and start the two already assigned formal shards."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from deploy_cluster import BASE, HOSTS, REL, put, remote, unit


def start(host):
    digest = remote('primary', f'sha256sum {BASE}/frozen-images.tar').decode().split()[0]
    put(host, BASE + '/fetch_images.py', Path(__file__).with_name('fetch_images.py').read_text())
    print(host, remote(host, f'python3 {BASE}/fetch_images.py {digest}').decode(), flush=True)
    # Local tunnel health check does not contact a model or spend tokens.
    print(host, remote(host, "python3 -c \"import urllib.request; "
        "print(urllib.request.urlopen('http://127.0.0.1:18089/health').read().decode())\"").decode(), flush=True)
    h = HOSTS[host]
    cmd = (f'/usr/local/bin/docker run --rm --name mc-r2-coordinator-{host} --network host '
           f'-v /var/run/docker.sock:/var/run/docker.sock -v {BASE}:{BASE} '
           f'-w {BASE}/source -e PYTHONPATH={BASE}/source -e TMPDIR={BASE}/tmp '
           '-e MARKETCLASH_LOCAL_RELAY=1 -e OPENROUTER_API_KEY=ssh-tunnel-only '
           'codeclash/generalization-coordinator:20261128 '
           f'python {BASE}/source/{REL}/scripts/run_shard.py --root {BASE}/grid-r2-{host} '
           f'--workers {h["workers"]} --sim-workers {h["sim_workers"]} '
           f'--model-concurrency {h["model_concurrency"]}')
    # The existing four-core host supplies its Docker CLI in /usr/bin.
    if host == 'fourcore': cmd = cmd.replace('/usr/local/bin/docker run', '/usr/bin/docker run', 1)
    print(host, unit(host, f'marketclash-r2-{host}', cmd), flush=True)


if __name__ == '__main__':
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(start, ['fourcore', 'twocore']))
