"""Test-retest of frozen bots: do the same programs keep their scores and their order on new days?

Takes the starter and every player's final version from finished tournaments, and scores each alone
with the background (the static score) in v1 and in v2, in BLOCKS blocks of BLOCK_DAYS new days.
Block b trades the days RETEST_SEED + b * BLOCK_DAYS onwards, so the blocks are independent tests:
they share no day with each other or with any other seed set (see RETEST_SEED).
No agent is called; the bots are the saved versions, unchanged.

Reports, per market:
- each bot's mean daily PnL in each block, and over all blocks with a 95% interval;
- Kendall's tau-b between the blocks' rankings for every pair of blocks, and the share of bot pairs
  whose order flips between two blocks.

Bots are agent-written code, so they run inside the arena's image without network
(progress.run_in_docker).

    python codeclash/arenas/marketclash/tools/retest.py logs/c6 logs/c7 logs/c8 logs/c9 logs/c10 logs/c11 \
        --out logs/retest
"""

import argparse
import itertools
import json
import shutil
import statistics
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluate import Scenario, estimate, market_json, series  # noqa: E402
from progress import run_in_docker  # noqa: E402
from rankings import kendall_tau, select_markets  # noqa: E402

RETEST_SEED = 30_000_000
"""Disjoint from every other seed set: evaluation (1,000,000), checkpoint set B (2,000,000), calibration
(3,000,000), validation (4,000,000 and 10,000,000), development (5,000,000), the flow fit (5,500,000),
ABIDES (20,000,000) and tournaments [1e9, 2e9). It started at 3,000,000 at first, which overlapped
the calibration days (DEVLOG 067)."""
BLOCKS = 5
BLOCK_DAYS = 50
CONTAINER_JOBS = 8
MARKETS = {"v1": asdict(Scenario()), "v2": asdict(Scenario(market_params=market_json("v2")))}


def bots(runs: list[Path]) -> list[dict]:
    """The common starter, then each run's final versions, labelled `<run> <player> r<round>`."""
    out = []
    for run in runs:
        outcomes = run / "outcomes.json"
        if outcomes.exists():
            players = json.loads(outcomes.read_text())["players"]
        else:
            # Multi-asset runs need not have the single-asset held-out outcome report.
            players = {}
            for version in sorted(json.loads((run / "progress/versions.json").read_text()), key=lambda v: v["round"]):
                player = version["player"]
                players[player] = {"final": f"{player} r{version['round']}"}
        if not out:
            first = next(iter(players))
            out.append({"label": "starter", "src": run / "progress" / "versions" / first / "r0" / "trader.py"})
        for player, row in players.items():
            rnd = int(row["final"].rsplit(" r", 1)[1])
            out.append(
                {
                    "label": f"{run.name} {player.removeprefix('deepseek-')} r{rnd}",
                    "src": run / "progress" / "versions" / player / f"r{rnd}" / "trader.py",
                }
            )
    for i, b in enumerate(out):
        b["path"] = f"versions/b{i:02d}/trader.py"
    return out


def report(
    labels: list[str], scores: dict[str, dict[str, list[list[float]]]], block_days=BLOCK_DAYS, seed=RETEST_SEED
) -> dict:
    blocks = len(next(iter(scores.values()))[labels[0]])
    out = {"blocks": blocks, "block_days": block_days, "seed": seed, "markets": {}}
    for market, by_bot in scores.items():
        means = {label: [statistics.fmean(block) for block in by_bot[label]] for label in labels}
        taus, flips = [], []
        for a, b in itertools.combinations(range(blocks), 2):
            xa, xb = [means[label][a] for label in labels], [means[label][b] for label in labels]
            taus.append(kendall_tau(xa, xb))
            pairs = list(itertools.combinations(range(len(labels)), 2))
            flips.append(sum((xa[i] - xa[j]) * (xb[i] - xb[j]) < 0 for i, j in pairs) / len(pairs))
        out["markets"][market] = {
            "bots": {
                label: {
                    "block_means": [round(m, 2) for m in means[label]],
                    "all_days": str(estimate([x for block in by_bot[label] for x in block])),
                }
                for label in labels
            },
            "kendall_tau_between_blocks": {
                "mean": round(statistics.fmean(taus), 3),
                "min": round(min(taus), 3),
                "max": round(max(taus), 3),
                "all": [round(t, 3) for t in taus],
            },
            "share_of_pairs_flipped": {"mean": round(statistics.fmean(flips), 3), "max": round(max(flips), 3)},
        }
    return out


def markdown(result: dict) -> str:
    lines = [
        "# Test-Retest of Frozen Bots",
        "",
        f"Each bot alone with the background, {result['blocks']} independent blocks of {result['block_days']} "
        f"days (seeds from {result['seed']}). Values are mean daily PnL in dollars.",
    ]
    for market, m in result["markets"].items():
        tau, flips = m["kendall_tau_between_blocks"], m["share_of_pairs_flipped"]
        lines += [
            "",
            f"## {market}",
            "",
            f"Kendall's tau-b between blocks: mean {tau['mean']}, lowest {tau['min']}. "
            f"Share of bot pairs whose order flips between two blocks: mean {flips['mean']:.1%}, "
            f"highest {flips['max']:.1%}.",
            "",
            "| Bot | " + " | ".join(f"Block {b + 1}" for b in range(result["blocks"])) + " | All days |",
            "|---" * (result["blocks"] + 2) + "|",
        ]
        order = sorted(m["bots"].items(), key=lambda kv: -statistics.fmean(kv[1]["block_means"]))
        for label, row in order:
            lines.append(
                f"| {label} | " + " | ".join(f"{x:+.2f}" for x in row["block_means"]) + f" | {row['all_days']} |"
            )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", type=Path, nargs="+", help="Scored tournament directories, such as logs/c6")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--markets", default="v1,v2", help="Named markets, including multi-pair-v2 and multi-basket-v2")
    parser.add_argument("--blocks", type=int, default=BLOCKS)
    parser.add_argument("--block-days", type=int, default=BLOCK_DAYS)
    parser.add_argument("--seed", type=int, default=RETEST_SEED)
    args = parser.parse_args(argv)
    if args.blocks < 2 or args.block_days < 2:
        parser.error("Use at least two blocks of two days")
    selected = select_markets(args.markets.split(","))
    kinds = {"symbols" in json.loads(s["market_params"] or "{}") for s in selected.values()}
    if len(kinds) != 1:
        parser.error("Retest single-asset and multi-asset policies separately")
    lineup = bots(args.runs)
    args.out.mkdir(parents=True, exist_ok=True)
    for b in lineup:
        dest = args.out / b["path"]
        shutil.copytree(b["src"].parent, dest.parent, dirs_exist_ok=True, symlinks=True)
    jobs = [
        {"kind": "static", "player": b["label"], "round": block, "market": market, "days": args.block_days,
         "seed": args.seed + block * args.block_days, "scenario": scenario, "agents": {"bot": b["path"]}}
        for market, scenario in selected.items()
        for block in range(args.blocks)
        for b in lineup
    ]  # fmt: skip
    (args.out / "jobs.json").write_text(json.dumps(jobs, indent=1))
    (args.out / "bots.json").write_text(json.dumps([{**b, "src": str(b["src"])} for b in lineup], indent=1))
    print(
        f"{len(lineup)} bots x {len(selected)} markets x {args.blocks} blocks, {len(jobs)} lineups of {args.block_days} days"
    )
    if args.plan_only:
        return 0
    run_in_docker(args.out, jobs=CONTAINER_JOBS)

    results = json.loads((args.out / "results.json").read_text())
    scores = {market: {b["label"]: [] for b in lineup} for market in selected}
    for market in selected:
        for block in range(args.blocks):
            for b in lineup:
                key = json.dumps(
                    {"kind": "static", "player": b["label"], "round": block, "market": market}, sort_keys=True
                )
                scores[market][b["label"]].append(series(results[key]["days"], "bot"))
    result = report([b["label"] for b in lineup], scores, args.block_days, args.seed)
    (args.out / "retest.json").write_text(json.dumps(result, indent=1))
    (args.out / "retest.md").write_text(markdown(result))
    print(markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
