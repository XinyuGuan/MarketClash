"""Ranking stability: do a tournament's bot versions keep their order when the market changes?

Scores every distinct bot version of a tournament alone with the background (the static score) in
several markets:
- v1, the C6 tournament's market;
- v2, the arena's default and C7's market;
- each accepted held-out configuration (markets/heldout/, made by heldout_markets.py);
- on request (--markets), each configuration of the v1 held-out family (markets/heldout-v1/).

The tournament's own market (v1 or v2) is compared day by day with the progress evaluation's static
runs (their first DAYS days), which checks that the current engine reproduces it.

Within a market, every version trades the same days (seeds from EVAL_SEED). Rankings are then
compared across markets with Kendall's tau-b. Versions with identical code are scored once, which
includes the two players' common starter bot.

Bots are agent-written code, so they run inside the arena's image without network
(progress.run_in_docker).

    python codeclash/arenas/marketclash/tools/rankings.py logs/c6/progress --out logs/c6/rankings
    python codeclash/arenas/marketclash/tools/rankings.py logs/c6/progress --markets held-out-v1 \
        --out logs/c6/rankings-heldout-v1
"""

import argparse
import itertools
import json
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluate import EVAL_SEED, MARKETS_DIR, Scenario, estimate, market_json, series  # noqa: E402
from progress import run_in_docker  # noqa: E402

DAYS = 100
CONTAINER_JOBS = 8
HELD_OUT_FAMILIES = {"held-out": "heldout", "held-out-v1": "heldout-v1"}
"""A family's name, as given to --markets, and its directory under markets/."""


def distinct_versions(progress: Path) -> list[dict]:
    seen, out = set(), []
    for v in json.loads((progress / "versions.json").read_text()):
        if v["fingerprint"] not in seen:
            seen.add(v["fingerprint"])
            out.append(
                {
                    **v,
                    "label": f"{v['player']} r{v['round']}",
                    "path": f"versions/{v['player']}/r{v['round']}/trader.py",
                }
            )
    return out


def markets() -> dict[str, dict]:
    out = {"v1": asdict(Scenario()), "v2": asdict(Scenario(market_params=market_json("v2")))}
    for path in sorted(MARKETS_DIR.glob("multi-*.json")):
        out[path.stem] = asdict(Scenario(market_params=market_json(path.stem), rng_mode="keyed_v1"))
    for family, directory in HELD_OUT_FAMILIES.items():
        for path in sorted((MARKETS_DIR / directory).glob("candidate_*.json")):
            config = json.loads(path.read_text())
            out[f"{family} {path.stem.split('_')[1]}"] = asdict(
                Scenario(
                    background=config["background"], market_params=json.dumps(config["market_params"], sort_keys=True)
                )
            )
    return out


def select_markets(names: list[str]) -> dict[str, dict]:
    """Markets by name; a held-out family's name stands for every one of its configurations."""
    available = markets()
    out = {}
    for name in names:
        matched = [m for m in available if m.startswith(f"{name} ")] if name in HELD_OUT_FAMILIES else [name]
        for m in matched:
            if m not in available:
                raise SystemExit(f"unknown market {m!r}; available: {', '.join(available)}")
            out[m] = available[m]
    return out


def kendall_tau(x: list[float], y: list[float]) -> float:
    """Kendall's tau-b."""
    concordant = discordant = ties_x = ties_y = 0
    for i, j in itertools.combinations(range(len(x)), 2):
        dx, dy = x[i] - x[j], y[i] - y[j]
        if dx == 0 and dy == 0:
            continue
        if dx == 0:
            ties_x += 1
        elif dy == 0:
            ties_y += 1
        elif (dx > 0) == (dy > 0):
            concordant += 1
        else:
            discordant += 1
    denom = ((concordant + discordant + ties_x) * (concordant + discordant + ties_y)) ** 0.5
    return (concordant - discordant) / denom if denom else float("nan")


def report(versions: list[dict], scores: dict[str, dict[str, list[float]]]) -> dict:
    names = list(scores)
    means = {m: [sum(scores[m][v["label"]]) / len(scores[m][v["label"]]) for v in versions] for m in names}
    taus = {f"{a} vs {b}": round(kendall_tau(means[a], means[b]), 3) for a, b in itertools.combinations(names, 2)}
    starter, finals = versions[0]["label"], {}
    for player in sorted({v["player"] for v in versions}):
        finals[player] = [v for v in versions if v["player"] == player][-1]["label"]
    beats_starter = {
        m: {
            player: str(estimate([a - b for a, b in zip(scores[m][final], scores[m][starter], strict=True)]))
            for player, final in finals.items()
        }
        for m in names
    }
    return {
        "days_per_market": DAYS,
        "versions": [v["label"] for v in versions],
        "static_pnl": {m: {v["label"]: str(estimate(scores[m][v["label"]])) for v in versions} for m in names},
        "kendall_tau": taus,
        "final_minus_starter": beats_starter,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("progress", type=Path, help="Output directory of progress.py for the tournament")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--markets", default="v1,v2,held-out", help="Comma-separated markets (default: v1,v2,held-out)")
    parser.add_argument("--plan-only", action="store_true")
    args = parser.parse_args(argv)
    versions = distinct_versions(args.progress)
    args.out.mkdir(parents=True, exist_ok=True)
    if not (args.out / "versions").exists():
        shutil.copytree(args.progress / "versions", args.out / "versions")
    plan = select_markets(args.markets.split(","))
    jobs = [
        {"kind": "static", "player": v["player"], "round": v["round"], "market": name, "days": DAYS, "seed": EVAL_SEED,
         "scenario": scenario, "agents": {"bot": v["path"]}}
        for name, scenario in plan.items()
        for v in versions
    ]  # fmt: skip
    (args.out / "jobs.json").write_text(json.dumps(jobs, indent=1))
    print(f"{len(versions)} versions x {len(plan)} markets, {len(jobs)} lineups of {DAYS} days")
    if args.plan_only:
        return 0
    run_in_docker(args.out, jobs=CONTAINER_JOBS)

    results = json.loads((args.out / "results.json").read_text())
    progress = json.loads((args.progress / "results.json").read_text())
    scores = {}
    for name in plan:
        scores[name] = {}
        for v in versions:
            key = json.dumps(
                {"kind": "static", "player": v["player"], "round": v["round"], "market": name}, sort_keys=True
            )
            scores[name][v["label"]] = series(results[key]["days"], "bot")
    result = report(versions, scores)
    progress_static = {
        (e["job"]["player"], e["job"]["round"]): e for e in progress.values() if e["job"]["kind"] == "static"
    }
    trained = next(iter(progress_static.values()))["job"].get("market", "v1")  # progress.py labels the market
    if trained in scores:
        reproduced = [
            v["label"]
            for v in versions
            if series(progress_static[(v["player"], v["round"])]["days"][:DAYS], "bot") == scores[trained][v["label"]]
        ]
        result[f"{trained}_reproduces_progress_evaluation"] = (
            f"{len(reproduced)} of {len(versions)} versions identical day by day"
        )
    (args.out / "rankings.json").write_text(json.dumps(result, indent=1))
    print(json.dumps(result["kendall_tau"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
