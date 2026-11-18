"""Inspect the actual agent image, including its initial and bare Git repositories."""

import subprocess

probe = """
import importlib.util
import subprocess
from pathlib import Path
import run_market

assert importlib.util.find_spec('multi_asset_strategy') is None
assert not any('multi_asset_strategy' in p.name for p in Path('/workspace').rglob('*'))
for repo in ('/workspace', '/opt/marketclash-origin.git'):
    commits = subprocess.check_output(['git', '-C', repo, 'rev-list', '--all'], text=True).splitlines()
    assert commits
    for commit in commits:
        files = subprocess.check_output(['git', '-C', repo, 'ls-tree', '-r', '--name-only', commit], text=True)
        assert 'multi_asset_strategy' not in files
        assert 'multi_baselines' not in files
print('Clean runtime imports; no reference solution in workspace or Git history')
"""
subprocess.run(
    ["docker", "run", "--rm", "--network", "none", "codeclash/marketclash:multi-v2", "python", "-c", probe],
    check=True,
)
