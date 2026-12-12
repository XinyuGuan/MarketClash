"""Simulate a baseline match, or replay the two archived versions from the paper."""
import argparse
import json
from pathlib import Path
from statistics import mean
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
ARENA = ROOT / "codeclash/arenas/marketclash"


def play(programs, options):
    with TemporaryDirectory() as temp:
        out = Path(temp) / "results.json"
        cmd = [sys.executable, "-B", "-S", str(ARENA / "runtime/run_market.py"),
               "--market-params", "@" + str(ARENA / "markets/multi-s5-v2.json"),
               "--steps", "1000", "--decision-timeout", "5", "--output", str(out)]
        for name, bot in programs.items():
            cmd.extend(["--agent", f"{name}={bot}"])
        subprocess.run(cmd + options, check=True, stdout=subprocess.DEVNULL)
        result = json.loads(out.read_text())["players"]
        for name, score in result.items():
            if score["errors"] or score["timeouts"] or score["days_disabled"]:
                raise RuntimeError(f"Execution failure for {name}: {score['error_samples']}")
        return result


def case():
    folder = ROOT / "case"
    profits = []
    for r in ("07", "08"):
        version = folder / f"r{r}.py"
        print(f"Replaying round {r}, 50 solo days ...", flush=True)
        score = play({"alpha": version}, ["--day-seeds-file", str(folder / "days.json")])["alpha"]
        if score["pnl_by_day"] != json.loads((folder / f"expected-{r}.json").read_text()):
            raise ValueError(f"Round {r} differs from the recorded daily series")
        profits.append(mean(score["pnl_by_day"]))
        print(f"Round {r}: {profits[-1]:+.2f} dollars/day, {score['conversions']} conversions")
    print(f"Change: {profits[1]-profits[0]:+.2f} dollars/day. All 100 daily profits verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="store_true", help="Run the archived 50-day comparison")
    args = parser.parse_args()
    if args.case:
        case()
    else:
        baseline = ARENA / "multi_baselines"
        scores = play({"arbitrage": baseline / "arbitrage.py", "maker": baseline / "market_maker.py"},
                      ["--seed", "123", "--sims", "1"])
        for name, score in scores.items():
            print(f"{name}: {score['mean_pnl']:+.2f} dollars/day, {score['fills']} fills, {score['errors']} errors")
