"""Evaluate frozen programs under the same two-asset trading contract."""

import copy
import hashlib
import json
import shutil
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STUDY = Path(__file__).resolve().parents[1]
PREVIOUS = ROOT / "experiments/2026-11-18-four-agent-direct-pilot"
ARENA = ROOT / "codeclash/arenas/marketclash"
sys.path.insert(0, str(ARENA / "tools"))
sys.path.insert(0, str(ARENA / "runtime"))
from evaluate import Scenario
from multi_asset_spec import MarketSpec

NAMES = ["v4-1", "v4-2", "v41-1", "v41-2"]


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def main():
    if (STUDY / "artifacts/start.json").exists():
        raise SystemExit("Existing run: do not overwrite frozen results.")
    started = time.time()
    baseline = json.loads((ARENA / "markets/multi-pair-v2.json").read_text())
    markets = {name: copy.deepcopy(baseline) for name in ["baseline", "low-vol", "high-vol", "less-noise"]}
    markets["low-vol"]["symbols"]["A"]["fundamental"].update(sigma=1.0, jump_sd=30.0)
    markets["high-vol"]["symbols"]["A"]["fundamental"].update(sigma=4.0, jump_sd=120.0)
    for symbol in ["A", "B"]:
        markets["less-noise"]["symbols"][symbol]["traders"]["noise"] = {"rate": 0.15}
    fingerprints = {}
    for name in NAMES:
        source = PREVIOUS / f"artifacts/programs/{name}/r3/trader.py"
        target = STUDY / f"artifacts/evaluation/versions/{name}/r3/trader.py"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        fingerprints[name] = hashlib.sha256(target.read_bytes()).hexdigest()
    jobs = []
    for name, params in markets.items():
        MarketSpec(params)
        assert params["conversions"] == baseline["conversions"]
        assert params["limits"] == baseline["limits"]
        assert list(params["symbols"]) == ["A", "B"]
        save(STUDY / f"configs/{name}.json", params)
        if name == "baseline":
            continue
        scenario = asdict(Scenario(steps=1000, market_params=json.dumps(params), rng_mode="keyed_v1"))
        for player in NAMES:
            jobs.append(
                {
                    "kind": "same-contract-regime",
                    "market": name,
                    "player": player,
                    "round": 3,
                    "days": 32,
                    "seed": 74000000,
                    "scenario": scenario,
                    "agents": {"bot": f"versions/{player}/r3/trader.py"},
                }
            )
    old = json.loads((PREVIOUS / "artifacts/evaluation/results.json").read_text())
    cached = {key: entry for key, entry in old.items() if entry["job"]["market"] == "multi-pair-v2-1000"}
    assert len(cached) == 4
    for entry in cached.values():
        job = entry["job"]
        assert json.loads(job["scenario"]["market_params"]) == baseline
        assert job["seed"] == 74000000 and job["days"] == 32 and job["scenario"]["steps"] == 1000
    save(STUDY / "artifacts/baseline-results.json", cached)
    save(STUDY / "artifacts/evaluation/jobs.json", jobs)
    save(
        STUDY / "artifacts/start.json",
        {
            "started_epoch": started,
            "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            "fingerprints": fingerprints,
            "baseline_source": str((PREVIOUS / "artifacts/evaluation/results.json").relative_to(ROOT)),
            "api_calls": 0,
        },
    )
    print("FROZEN: four unchanged programs, three new regimes, 32 days each; exact baseline reused.", flush=True)
    subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "-v",
            f"{ARENA}:/root/marketclash:ro",
            "-v",
            f"{STUDY}:/root/experiment",
            "codeclash/marketclash:multi-v2",
            "python",
            "/root/experiment/scripts/worker.py",
            "/root/experiment/artifacts/evaluation",
        ],
        check=True,
    )
    save(STUDY / "artifacts/finished.json", {"elapsed_seconds": time.time() - started})
    print("COMPLETE", time.time() - started, flush=True)


if __name__ == "__main__":
    main()
