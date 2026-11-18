import json
import time

from run import STUDY, simulate

while not (STUDY / "artifacts/evaluation-finished.json").exists():
    time.sleep(3)
primary = json.loads((STUDY / "artifacts/evaluation/jobs.json").read_text())
scenario = primary[0]["scenario"]
names = ["v4-1", "v4-2", "v41-1", "v41-2"]
jobs = [
    {
        "kind": "intermediate",
        "player": n,
        "round": r,
        "market": "multi-pair-v2-1000",
        "days": 16,
        "seed": 74000000,
        "scenario": scenario,
        "agents": {"bot": f"versions/{n}/r{r}/trader.py"},
    }
    for r in [1, 2]
    for n in names
]
simulate(STUDY / "artifacts/intermediate", jobs, STUDY / "artifacts/programs")
print("Matched evaluation of all intermediate versions completed.", flush=True)
