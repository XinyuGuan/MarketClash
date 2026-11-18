"""Bounded six-agent pilot using the unchanged CodeClash PvP pipeline."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from codeclash.tournaments.pvp import PvpTournament  # noqa: E402

STUDY = Path(__file__).resolve().parents[1]
os.environ["MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT"] = "2"
config = yaml.safe_load((STUDY / "configs/pilot.yaml").read_text())
parent = STUDY / "artifacts/tournament"
parent.mkdir(parents=True, exist_ok=True)
commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
(parent / "run_manifest.txt").write_text(f"commit: {commit}\nconfig: {STUDY / 'configs/pilot.yaml'}\n")
started = time.time()
(STUDY / "artifacts/start.json").write_text(json.dumps({"started_epoch": started, "source_commit": commit}) + "\n")
tournament = PvpTournament(
    config, output_dir=parent / "run", cleanup=True, early_stop=lambda winners: time.time() - started >= 20 * 60
)
tournament.run()
(STUDY / "artifacts/training-finished.json").write_text(json.dumps({"elapsed_seconds": time.time() - started}) + "\n")
