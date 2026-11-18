"""Freeze all final programs, then evaluate them on the four predeclared settings."""

import json
import shutil
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STUDY = Path(__file__).resolve().parents[1]
ARENA = ROOT / "codeclash/arenas/marketclash"
sys.path.insert(0, str(ARENA / "tools"))
from evaluate import Scenario  # noqa: E402
from progress import rebuild_versions, run_in_docker  # noqa: E402


def main():
    while not (STUDY / "artifacts/training-finished.json").exists():
        time.sleep(5)
    started = time.time()
    run = STUDY / "artifacts/tournament/run"
    out = STUDY / "artifacts/evaluation"
    out.mkdir(parents=True, exist_ok=True)
    versions = rebuild_versions(run, out)
    (out / "versions.json").write_text(json.dumps(versions, indent=2) + "\n")
    last = max(v["round"] for v in versions)
    finals = [v for v in versions if v["round"] == last]
    assert len(finals) == 6
    jobs = []
    for market, steps in [
        ("multi-pair-v2", 1000),
        ("multi-pair-v2", 500),
        ("multi-basket-v2", 1000),
        ("multi-basket-v2", 500),
    ]:
        params = json.loads((ARENA / "markets" / f"{market}.json").read_text())
        scenario = asdict(Scenario(steps=steps, market_params=json.dumps(params, sort_keys=True), rng_mode="keyed_v1"))
        for v in finals:
            jobs.append(
                {
                    "kind": "transfer",
                    "player": v["player"],
                    "round": last,
                    "market": f"{market}-{steps}",
                    "days": 32,
                    "seed": 72_000_000,
                    "scenario": scenario,
                    "agents": {"bot": f"versions/{v['player']}/r{last}/trader.py"},
                }
            )
    (out / "jobs.json").write_text(json.dumps(jobs, indent=2) + "\n")
    (STUDY / "analysis/frozen-programs.json").write_text(json.dumps(finals, indent=2) + "\n")
    run_in_docker(out, jobs=4)
    (STUDY / "artifacts/evaluation-finished.json").write_text(
        json.dumps({"elapsed_seconds": time.time() - started, "jobs": len(jobs)}) + "\n"
    )

    # Optional matched-day intermediate-version check, after the primary transfer table exists.
    total = time.time() - json.loads((STUDY / "artifacts/start.json").read_text())["started_epoch"]
    if total < 30 * 60 and last > 1:
        middle = STUDY / "artifacts/intermediate"
        middle.mkdir(parents=True, exist_ok=True)
        shutil.copytree(out / "versions", middle / "versions", dirs_exist_ok=True)
        scenario = jobs[0]["scenario"]
        mids = [
            {
                "kind": "intermediate",
                "player": v["player"],
                "round": v["round"],
                "market": "multi-pair-v2-1000",
                "days": 16,
                "seed": 72_000_000,
                "scenario": scenario,
                "agents": {"bot": f"versions/{v['player']}/r{v['round']}/trader.py"},
            }
            for v in versions
            if 0 < v["round"] < last
        ]
        (middle / "jobs.json").write_text(json.dumps(mids, indent=2) + "\n")
        run_in_docker(middle, jobs=4)
        (STUDY / "artifacts/intermediate-finished.json").write_text(json.dumps({"jobs": len(mids)}) + "\n")


if __name__ == "__main__":
    main()
