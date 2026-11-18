import argparse
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

repo = Path(__file__).resolve().parents[3]
arena = repo / "codeclash/arenas/marketclash"
parser = argparse.ArgumentParser(description="Compare 18 complete single-asset days against commit 211d8a2.")
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
root = args.out.resolve()
if root.exists() and any(root.iterdir()):
    parser.error("--out must be a new or empty directory")
root.mkdir(parents=True, exist_ok=True)
raw = subprocess.check_output(["git", "archive", "211d8a2", "codeclash/arenas/marketclash/runtime"], cwd=repo)
with tarfile.open(fileobj=io.BytesIO(raw)) as t:
    t.extractall(root / "old-source", filter="data")
old = root / "old-source/codeclash/arenas/marketclash/runtime"
new = arena / "runtime"
policies = root / "probes"
policies.mkdir(exist_ok=True)
(policies / "cancel.py").write_text("""def on_step(o):
    if o['open_orders']:
        return [{'type':'cancel','order_id':x['order_id']} for x in o['open_orders']]
    if o['best_bid'] is None: return []
    return [{'type':'limit','side':'buy','price':o['best_bid']-2,'qty':1}]
""")
(policies / "closing.py").write_text("""def on_step(o):
    if o['step'] < o['n_steps']-20: return []
    return [{'type':'market','side':'buy','qty':min(2,max(0,30-o['position']))}] if o['position']<30 else []
""")
bots = {
    name: arena / "baselines" / f"{name}.py"
    for name in ("noop", "naive_mm", "inventory_mm", "momentum", "mean_reversion")
}
bots.update(cancel=policies / "cancel.py", closing=policies / "closing.py")
heldout = json.loads((arena / "markets/heldout/candidate_09.json").read_text())
scenarios = {
    "v1": ({}, None),
    "v2": (json.loads((arena / "markets/v2.json").read_text()), None),
    "heldout09": (heldout["market_params"], heldout["background"]),
}
records = []
for market, (params, background) in scenarios.items():
    for mark in ("fundamental", "last"):
        for label, runtime in [("old", old), ("new", new)]:
            out = root / market / mark / label
            out.mkdir(parents=True, exist_ok=True)
            cmd = [
                sys.executable,
                str(runtime / "run_market.py"),
                "--sims",
                "3",
                "--steps",
                "1000",
                "--seed",
                "81000000",
                "--decision-timeout",
                "0.5",
                "--market-params",
                json.dumps(params),
                "--mark",
                mark,
                "--output",
                str(out / "results.json"),
            ]
            if background:
                cmd += ["--background", background]
            for name, path in bots.items():
                cmd += ["--agent", f"{name}={path}"]
            with (out / "console.txt").open("w") as log:
                subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True)
        for i in range(3):
            a = root / market / mark / "old/days" / f"day_{i}.json"
            b = root / market / mark / "new/days" / f"day_{i}.json"
            assert a.read_bytes() == b.read_bytes(), (market, mark, i)
            d = json.loads(b.read_text())
            assert all(v["errors"] == v["timeouts"] == 0 for v in d["bots"].values())
            records.append({"market": market, "mark": mark, "seed": 81000000 + i, "byte_identical": True})
        print(market, mark, "3/3 byte-identical, seven programs, zero errors/timeouts", flush=True)
(root / "verification.json").write_text(
    json.dumps({"old_commit": "211d8a2", "steps": 1000, "bots": list(bots), "days": records}, indent=2) + "\n"
)
print("18/18 legacy days byte-identical.", flush=True)
