"""Continue from the declared engineering pilot into the authorized 420-run grid."""

import argparse
import json
import math
import subprocess
import tarfile
import time
from pathlib import Path

from codeclash import REPO_DIR
from codeclash.experiments.market_social.artifacts import atomic_json

from .protocol import day_schedule, read_json
from .train import Scheduler, initialize, now


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    args = parser.parse_args()
    pilot = args.base / "timing-pilot"
    calibration = args.base / "calibration/result.json"
    root = args.base / "data"
    report = args.base / "launch-status.json"
    while True:
        config = read_json(pilot / "config.json")
        jobs = config["jobs"]
        finished = all((pilot / "runs" / j["run_id"] / "completed.json").exists() for j in jobs)
        failures = [read_json(p) for p in pilot.glob("runs/*/status.json") if read_json(p)["state"] == "error"]
        state = {
            "utc": now(),
            "state": "waiting_for_engineering_checks",
            "pilot_completed": finished,
            "calibration_completed": calibration.exists(),
            "formal_runs_queued": 420,
        }
        atomic_json(report, state)
        if failures:
            raise RuntimeError(f"Engineering pilot failed; formal calls not started: {failures}")
        calibration_service = subprocess.run(
            ["systemctl", "is-failed", "marketclash-d41-calibration"], capture_output=True, text=True
        )
        if calibration_service.stdout.strip() == "failed":
            raise RuntimeError("Calibration process failed; formal calls not started")
        if finished and calibration.exists():
            break
        time.sleep(30)
    evidence = read_json(calibration)
    widths = {probe: row["blocks"]["32"]["estimated_95_halfwidth"] for probe, row in evidence["results"].items()}
    # 32 development seeds are the registered feedback budget. Report its actual
    # resolution; never assert $5 precision when these reference probes do not support it.
    # Offline estimation can use more days without regenerating any training trajectories.
    precision = {
        "development_seeds": 32,
        "seat_assignments": 2,
        "fixed_probe_95_halfwidth_usd": widths,
        "finest_reported_resolution_usd": max(5, 5 * math.ceil(max(widths.values()) / 5)),
        "supports_five_dollar_scale_on_probes": max(widths.values()) <= 5,
        "frozen_before_formal_models": now(),
        "decision": "Keep the registered 32-day development feedback budget; freeze the measured coarser resolution if needed. Final held-out estimation precision remains separately calibrated.",
    }
    if not (root / "config.json").exists():
        design = read_json(REPO_DIR / "docs/plans/code-adaptation-generalization-design.json")
        markets = read_json(REPO_DIR / "docs/plans/code-adaptation-generalization-markets.json")
        excluded = {
            row["seed"] for row in day_schedule("generalization-calibration-only-20261128", 0, evidence["days"], 4)
        }
        pilot_config = read_json(pilot / "config.json")
        pilot_secrets = read_json(pilot / "private/seeds.json")
        for job in pilot_config["jobs"]:
            for r in range(job["rounds"] + 1):
                excluded.update(
                    row["seed"]
                    for row in day_schedule(pilot_secrets[job["run_id"]], r, pilot_config["development_seed_count"], 4)
                )
        initialize(root, design, markets, excluded_seeds=excluded)
        atomic_json(root / "development-precision.json", precision)
        with tarfile.open(root / "source-at-launch.tar.gz", "w:gz") as archive:
            for name in (
                "codeclash",
                "configs/mini/default.yaml",
                "configs/mini/market_generalization.yaml",
                "configs/mini/litellm_custom_model_config.yaml",
                "docs/plans",
                "pyproject.toml",
            ):
                archive.add(
                    REPO_DIR / name, arcname=name, filter=lambda item: None if "__pycache__" in item.name else item
                )
        (root / "pip-freeze.txt").write_text(
            subprocess.check_output([str(args.base / "venv/bin/pip"), "freeze"], text=True)
        )
    atomic_json(
        report,
        {
            "utc": now(),
            "state": "formal_queue_running",
            "formal_runs_queued": 420,
            "trajectory_workers": 2,
            "simulation_workers": 8,
            "model_request_concurrency": 8,
            "precision": precision,
        },
    )
    print(json.dumps(read_json(report)), flush=True)
    Scheduler(root, sim_workers=8, model_concurrency=8).run(workers=2)
    atomic_json(report, {"utc": now(), "state": "formal_queue_completed", "formal_runs_completed": 420})


if __name__ == "__main__":
    main()
