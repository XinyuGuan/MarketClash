"""Copy finished static runs from a rankings.py output into a panel.py output directory.

Static runs have the same keys and scenarios in both tools, so panel.py then skips them. Without this
step panel.py runs them again and gets the same values.

    python marketclash/scripts/seed_static.py logs/c7/rankings logs/c7/panel v2,held-out \\
        "deepseek-v4-flash r0;deepseek-v4-flash r15;deepseek-v4.1-flash r2"

The last argument is "all" or a semicolon-separated list of version labels.
"""

import json
import sys
from pathlib import Path

rankings, out, markets_prefixes, versions = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3].split(","), sys.argv[4]
results = json.loads((rankings / "results.json").read_text())
wanted = None if versions == "all" else {tuple(v.rsplit(" r", 1)) for v in versions.split(";")}
seed = {}
for key, entry in results.items():
    k = json.loads(key)
    if k["kind"] != "static" or not any(k["market"] == p or k["market"].startswith(p + " ") for p in markets_prefixes):
        continue
    if wanted is not None and (k["player"], str(k["round"])) not in wanted:
        continue
    seed[key] = entry
out.mkdir(parents=True, exist_ok=True)
path = out / "results.json"
existing = json.loads(path.read_text()) if path.exists() else {}
path.write_text(json.dumps({**seed, **existing}))
print(f"seeded {len(seed)} static runs into {path}")
