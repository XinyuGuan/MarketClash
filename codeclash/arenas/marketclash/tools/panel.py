"""Score a tournament's bot versions against MarketClash's fixed reference panel (panel/panel.json).

A tournament's own scores are relative: a player wins a round against whatever its opponent is. The
panel gives scores that can be compared across tournaments and models, because every bot trades the
same evaluation days, in the same markets, against the same frozen opponents:
- static: alone with the background traders;
- panel: in a two-bot lineup with each panel member in turn. A day's panel score is the bot's PnL
  averaged over the members, so the panel score is paired across bots day by day.

Markets are named as in rankings.py. "held-out" stands for every accepted held-out configuration, and
the report adds their per-day average ("held-out mean"). Definitions, days and the uses of each score
are fixed in marketclash/doc/benchmark-protocol.md.

Bots are agent-written code, and so are some panel members, so all lineups run inside the arena's
image without network (progress.run_in_docker).

    python codeclash/arenas/marketclash/tools/panel.py logs/c6/progress --out logs/c6/panel-v2 --markets v2
"""

import argparse
import hashlib
import json
import shutil
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluate import EVAL_SEED, estimate, series  # noqa: E402
from progress import run_in_docker  # noqa: E402
from rankings import distinct_versions, kendall_tau, select_markets  # noqa: E402

PANEL_DIR = Path(__file__).resolve().parents[1] / "panel"
DAYS = 100
CONTAINER_JOBS = 8
HELD_OUT = "held-out"
HELD_OUT_MEAN = "held-out mean"


def panel_members(multi=False) -> list[dict]:
    """Frozen references, including every helper module used by multi-asset policies."""
    manifest = PANEL_DIR / ("multi-v2.json" if multi else "panel.json")
    members = json.loads(manifest.read_text())["members"]
    for m in members:
        files = [(m["file"], m["sha256"])]
        files.extend((v["file"], v["sha256"]) for v in m.get("dependencies", {}).values())
        for filename, expected in files:
            digest = hashlib.sha256((PANEL_DIR / filename).read_bytes()).hexdigest()
            if digest != expected:
                raise SystemExit(f"panel member {m['name']} changed: {filename} no longer matches {manifest.name}")
    return members


def _key(kind: str, version: dict, market: str, versus: str | None = None) -> str:
    key = {"kind": kind, "player": version["player"], "round": version["round"], "market": market}
    if versus is not None:
        key["versus"] = versus
    return json.dumps(key, sort_keys=True)


def plan(versions: list[dict], plan_markets: dict[str, dict], members: list[dict], days: int) -> list[dict]:
    jobs = []
    for name, scenario in plan_markets.items():
        for v in versions:
            base = {"player": v["player"], "round": v["round"], "market": name, "days": days, "seed": EVAL_SEED}
            jobs.append({"kind": "static", **base, "scenario": scenario, "agents": {"bot": v["path"]}})
            for m in members:
                jobs.append(
                    {"kind": "panel", **base, "versus": m["name"], "scenario": scenario,
                     "agents": {"bot": v["path"], "panel": f"versions/_panel/{m['name']}/trader.py"}}
                )  # fmt: skip
    return jobs


def _mean_by_day(columns: list[list[float]]) -> list[float]:
    return [statistics.fmean(day) for day in zip(*columns, strict=True)]


def report(versions: list[dict], names: list[str], members: list[dict], results: dict) -> dict:
    """Static and panel scores per version and market, plus the held-out mean and progress over the starter."""
    by_day = {}  # label -> market -> {"static": [...], "panel": [...], member: [...]}
    for v in versions:
        by_day[v["label"]] = {}
        for name in names:
            cell = {"static": series(results[_key("static", v, name)]["days"], "bot")}
            for m in members:
                cell[m["name"]] = series(results[_key("panel", v, name, m["name"])]["days"], "bot")
            cell["panel"] = _mean_by_day([cell[m["name"]] for m in members])
            by_day[v["label"]][name] = cell
        held_out = [n for n in names if n.startswith(f"{HELD_OUT} ")]
        if held_out:
            by_day[v["label"]][HELD_OUT_MEAN] = {
                score: _mean_by_day([by_day[v["label"]][n][score] for n in held_out]) for score in ("static", "panel")
            }
    cells = names + ([HELD_OUT_MEAN] if HELD_OUT_MEAN in by_day[versions[0]["label"]] else [])
    scores = {
        label: {
            market: {score: str(estimate(values)) for score, values in cell.items()} for market, cell in row.items()
        }
        for label, row in by_day.items()
    }
    out = {"days": len(by_day[versions[0]["label"]][names[0]]["static"]), "members": [m["name"] for m in members]}
    out["scores"] = scores
    if len(versions) >= 5:  # a rank correlation over fewer versions says little
        out["kendall_tau_static_vs_panel"] = {
            market: round(
                kendall_tau(
                    [statistics.fmean(by_day[v["label"]][market]["static"]) for v in versions],
                    [statistics.fmean(by_day[v["label"]][market]["panel"]) for v in versions],
                ),
                3,
            )
            for market in cells
        }
    starter = next((v for v in versions if v["round"] == 0), None)
    if starter is not None:
        finals = {}
        for v in versions:
            if v["player"] != starter["player"] or v["round"] != 0:
                finals[v["player"]] = v
        out["final_minus_starter"] = {
            f"{player} r{final['round']}": {
                market: {
                    score: str(
                        estimate(
                            [
                                a - b
                                for a, b in zip(
                                    by_day[final["label"]][market][score],
                                    by_day[starter["label"]][market][score],
                                    strict=True,
                                )
                            ]
                        )
                    )
                    for score in ("static", "panel")
                }
                for market in cells
            }
            for player, final in finals.items()
        }
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("progress", type=Path, help="Output directory of progress.py for the tournament")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--versions", default=None, help="Semicolon-separated version labels (default: all)")
    parser.add_argument("--markets", default=f"v2,{HELD_OUT}", help="Comma-separated markets (default: v2,held-out)")
    parser.add_argument("--days", type=int, default=DAYS)
    parser.add_argument("--plan-only", action="store_true")
    args = parser.parse_args(argv)
    versions = distinct_versions(args.progress)
    if args.versions:
        wanted = args.versions.split(";")
        versions = [v for v in versions if v["label"] in wanted]
    plan_markets = select_markets(args.markets.split(","))
    kinds = {"symbols" in json.loads(s["market_params"] or "{}") for s in plan_markets.values()}
    if len(kinds) != 1:
        parser.error("Use separate panel evaluations for single-asset and multi-asset markets")
    members = panel_members(multi=kinds == {True})
    args.out.mkdir(parents=True, exist_ok=True)
    if not (args.out / "versions").exists():
        shutil.copytree(args.progress / "versions", args.out / "versions")
    for m in members:
        target = args.out / "versions" / "_panel" / m["name"] / "trader.py"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PANEL_DIR / m["file"], target)
        for name, dependency in m.get("dependencies", {}).items():
            shutil.copyfile(PANEL_DIR / dependency["file"], target.parent / name)
    jobs = plan(versions, plan_markets, members, args.days)
    (args.out / "jobs.json").write_text(json.dumps(jobs, indent=1))
    print(
        f"{len(versions)} versions x {len(plan_markets)} markets x (1 + {len(members)} lineups), {args.days} days each"
    )
    if args.plan_only:
        return 0
    run_in_docker(args.out, jobs=CONTAINER_JOBS)
    results = json.loads((args.out / "results.json").read_text())
    result = report(versions, list(plan_markets), members, results)
    (args.out / "panel.json").write_text(json.dumps(result, indent=1))
    print(json.dumps(result.get("final_minus_starter", {}), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
