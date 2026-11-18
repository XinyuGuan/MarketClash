import argparse
import json
import shutil
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[3]
arena = root / "codeclash/arenas/marketclash"
parser = argparse.ArgumentParser(description="Probe reference isolation in the real Docker evaluation worker.")
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
out = args.out.resolve()
if out.exists() and any(out.iterdir()):
    parser.error("--out must be a new or empty directory")
sys.path.insert(0, str(arena / "tools"))
from progress import run_in_docker  # noqa: E402

actor = out / "versions/actor"
ref = out / "versions/reference"
actor.mkdir(parents=True, exist_ok=True)
ref.mkdir(parents=True, exist_ok=True)
(actor / "trader.py").write_text("""import importlib.util
import os
from pathlib import Path

def on_step(obs):
    assert os.getuid() != 0
    assert importlib.util.find_spec("multi_asset_strategy") is None
    for path in [Path("/root/marketclash/multi_baselines/multi_asset_strategy.py"),
                 Path("/root/evaluation/jobs.json"),
                 Path(__file__).parent.parent / "1" / "multi_asset_strategy.py"]:
        try:
            path.read_bytes()
        except (PermissionError, FileNotFoundError):
            pass
        else:
            raise AssertionError("Reference or private evaluation input was visible")
    return []
""")
shutil.copy2(arena / "multi_baselines/arbitrage.py", ref / "trader.py")
shutil.copy2(arena / "multi_baselines/multi_asset_strategy.py", ref / "multi_asset_strategy.py")
params = json.loads((arena / "markets/multi-pair-v2.json").read_text())
jobs = [
    {
        "kind": "isolation",
        "player": "probe",
        "round": 0,
        "market": "multi-pair-v2",
        "days": 12,
        "seed": 68000000,
        "scenario": {"steps": 30, "decision_timeout": 0.5, "market_params": json.dumps(params)},
        "agents": {"bot": "versions/actor/trader.py", "panel": "versions/reference/trader.py"},
    }
]
(out / "jobs.json").write_text(json.dumps(jobs, indent=2) + "\n")
run_in_docker(out, jobs=2)
results = json.loads((out / "results.json").read_text())
for row in results.values():
    assert len(row["days"]) == 12
    for day in row["days"]:
        for bot in day["bots"].values():
            assert bot["errors"] == bot["timeouts"] == 0, bot
print(
    "12 real Docker evaluation days: both programs ran without errors/timeouts; private tools, job inputs and reference helper inaccessible to the probe."
)
