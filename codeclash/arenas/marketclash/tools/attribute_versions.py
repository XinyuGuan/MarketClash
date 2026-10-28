"""Where do a tournament's bot versions make their money? Profit attribution in several markets.

For chosen bot versions (labels as in rankings.py, e.g. "deepseek-v4-flash r12"), runs each alone in
each market and splits the daily PnL into spread, value and holding parts (attribution.py). It uses
the same evaluation days as rankings.py. Bots are agent-written code, so they run inside the arena's
image without network.

    python codeclash/arenas/marketclash/tools/attribute_versions.py logs/c6/progress --out logs/c6/attribution \\
        --versions "deepseek-v4-flash r0;deepseek-v4-flash r12" --markets v1,v2,held-out

Markets are named as in rankings.py; "held-out" stands for every accepted held-out configuration.
"""

import argparse
import json
import shutil
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluate import EVAL_SEED, estimate  # noqa: E402
from panel import select_markets  # noqa: E402
from progress import run_in_docker  # noqa: E402
from rankings import DAYS, distinct_versions  # noqa: E402

PARTS = ("spread", "value", "holding")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("progress", type=Path, help="Output directory of progress.py for the tournament")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--versions", required=True, help="Semicolon-separated version labels")
    parser.add_argument("--markets", default="v1,v2", help="Comma-separated market versions")
    args = parser.parse_args(argv)
    wanted = args.versions.split(";")
    versions = [v for v in distinct_versions(args.progress) if v["label"] in wanted]
    args.out.mkdir(parents=True, exist_ok=True)
    if not (args.out / "versions").exists():
        shutil.copytree(args.progress / "versions", args.out / "versions")
    plan = select_markets(args.markets.split(","))
    markets = list(plan)
    jobs = [
        {"kind": "attribution", "player": v["player"], "round": v["round"], "market": m, "days": DAYS, "seed": EVAL_SEED,
         "scenario": {**plan[m], "attribution": True}, "agents": {"bot": v["path"]}}
        for m in markets
        for v in versions
    ]  # fmt: skip
    (args.out / "jobs.json").write_text(json.dumps(jobs, indent=1))
    run_in_docker(args.out)
    results = json.loads((args.out / "results.json").read_text())
    summary = {}
    for m in markets:
        for v in versions:
            key = json.dumps(
                {"kind": "attribution", "player": v["player"], "round": v["round"], "market": m}, sort_keys=True
            )
            days = [d["bots"]["bot"] for d in results[key]["days"]]
            summary[f"{v['label']} in {m}"] = {
                "pnl": str(estimate([d["pnl"] for d in days])),
                **{part: str(estimate([d["attribution"][part] for d in days])) for part in PARTS},
                "mean_abs_final_position": round(statistics.fmean(abs(d["final_position"]) for d in days), 1),
            }
    (args.out / "attribution.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
