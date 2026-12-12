"""Optional native CodeClash development. Dry-run by default."""
import argparse
import os
from pathlib import Path

import yaml


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["competition", "independent"])
    parser.add_argument("--run-paid", action="store_true", help="Create containers and call the model provider")
    args = parser.parse_args()
    path = Path(__file__).resolve().parent / "configs" / (args.mode + ".yaml")
    config = yaml.safe_load(path.read_text())
    players = config["players"]
    rounds = config["tournament"]["rounds"]
    steps = [p["config"]["agent"]["step_limit"] for p in players]
    print(f"{len(players)} agent(s), {rounds} rounds, {config['game']['sims_per_round']} days per round, "
          f"{sum(steps)*rounds} total model call limit")
    if not args.run_paid:
        print("Configuration preview only. No Docker or API calls.")
        return
    if not os.environ.get("OPENROUTER_API_KEY"):
        parser.error("Set OPENROUTER_API_KEY in the host environment.")
    from codeclash.tournaments.pvp import PvpTournament
    from datetime import datetime
    out = Path("logs") / (args.mode + "-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    print(f"Recording development in {out}")
    PvpTournament(config, output_dir=out, cleanup=True).run()


if __name__ == "__main__":
    main()
