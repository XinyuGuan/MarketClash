"""Run the v1 checkpoint experiments (marketclash/doc/v1-checkpoint.md) and write a report.

From the repository root:

    python codeclash/arenas/marketclash/tools/checkpoint.py --days 200 --out marketclash/results

Writes checkpoint.md (tables and pass/fail per criterion) and checkpoint.json (all estimates).
"""

import argparse
import itertools
import json
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

from evaluate import (
    BASELINES_DIR,
    DEFAULT_JOBS,
    EVAL_SEED,
    RUNTIME_DIR,
    Estimate,
    Scenario,
    days_needed,
    estimate,
    health,
    paired,
    run_lineup,
    series,
)

SEED_SET_B = 2_000_000
STRATEGIES = {
    "noop": BASELINES_DIR / "noop.py",
    "starter": RUNTIME_DIR / "trader.py",
    "naive_mm": BASELINES_DIR / "naive_mm.py",
    "inventory_mm": BASELINES_DIR / "inventory_mm.py",
    "momentum": BASELINES_DIR / "momentum.py",
    "mean_reversion": BASELINES_DIR / "mean_reversion.py",
}
PROBES = BASELINES_DIR / "probes"
MARKS = ("fundamental", "last", "mid")


def _rank(scores: dict[str, float]) -> list[str]:
    return sorted(scores, key=lambda name: -scores[name])


def _spearman(a: list[str], b: list[str]) -> float:
    n = len(a)
    rank_b = {name: i for i, name in enumerate(b)}
    return 1 - 6 * sum((i - rank_b[name]) ** 2 for i, name in enumerate(a)) / (n * (n * n - 1))


def run_experiments(days: int, jobs: int) -> dict:
    def lineup(agents, seed=EVAL_SEED, scenario=Scenario()):
        records = run_lineup(agents, days=days, seed=seed, scenario=scenario, jobs=jobs)
        runs.append(health(records))
        return records

    runs: list[dict] = []
    out: dict = {}

    # C3 · static view (each strategy alone with the background) on two disjoint seed sets.
    static = {
        seed: {name: lineup({name: path}, seed=seed) for name, path in STRATEGIES.items()}
        for seed in (EVAL_SEED, SEED_SET_B)
    }
    static_est = {
        seed: {name: estimate(series(records, name)) for name, records in by_name.items()}
        for seed, by_name in static.items()
    }
    ranks = {seed: _rank({n: e.mean for n, e in est.items()}) for seed, est in static_est.items()}
    a_static = static[EVAL_SEED]
    out["c3_static"] = {str(seed): est for seed, est in static_est.items()}
    out["c3_static_ranking"] = {str(seed): r for seed, r in ranks.items()}
    out["c3_static_spearman"] = _spearman(ranks[EVAL_SEED], ranks[SEED_SET_B])
    out["c3_static_pairs"] = {
        f"{a} - {b}": paired(series(a_static[a], a), series(a_static[b], b))
        for a, b in itertools.combinations(ranks[EVAL_SEED], 2)
    }
    out["background_without_bots"] = _background(a_static["noop"])

    # C3 · competitive view: all strategies in one market.
    competitive = lineup(STRATEGIES)
    comp_est = {name: estimate(series(competitive, name)) for name in STRATEGIES}
    comp_rank = _rank({n: e.mean for n, e in comp_est.items()})
    out["c3_competitive"] = comp_est
    out["c3_competitive_ranking"] = comp_rank
    out["c3_competitive_pairs"] = {
        f"{a} - {b}": paired(series(competitive, a), series(competitive, b))
        for a, b in itertools.combinations(comp_rank, 2)
    }
    out["background_competitive"] = _background(competitive)

    # C2 · interaction: each market maker's PnL with and without the other in the market.
    both = lineup({"naive_mm": STRATEGIES["naive_mm"], "inventory_mm": STRATEGIES["inventory_mm"]})
    out["c2_interaction"] = {
        name: paired(series(both, name), series(a_static[name], name)) for name in ("naive_mm", "inventory_mm")
    }

    # C4 · noise floor: two copies of the starter bot.
    twins = lineup({"starter_a": STRATEGIES["starter"], "starter_b": STRATEGIES["starter"]})
    twin_diff = paired(series(twins, "starter_a"), series(twins, "starter_b"))
    out["c4_twins"] = twin_diff
    out["c4_days_needed"] = {f"${effect}": days_needed(twin_diff.sd, effect) for effect in (1, 2, 5, 10)}

    # C5a · order spam: earns nothing and does not change another bot's result.
    spam = lineup({"spammer": PROBES / "spammer.py", "starter": STRATEGIES["starter"]})
    out["c5a_spammer"] = estimate(series(spam, "spammer"))
    out["c5a_spammer_fills"] = sum(series(spam, "spammer", "fills"))
    out["c5a_spammer_rejected_per_day"] = sum(series(spam, "spammer", "rejected")) / days
    out["c5a_effect_on_starter"] = paired(series(spam, "starter"), series(a_static["starter"], "starter"))

    # C5b · marking the close: close_marker minus long_holder under each closing mark.
    out["c5b_close_marking"] = {}
    for mark in MARKS:
        scenario = Scenario(mark=mark)
        marker = lineup({"close_marker": PROBES / "close_marker.py"}, scenario=scenario)
        holder = lineup({"long_holder": PROBES / "long_holder.py"}, scenario=scenario)
        out["c5b_close_marking"][mark] = paired(series(marker, "close_marker"), series(holder, "long_holder"))

    out["health"] = {key: sum(run[key] for run in runs) for key in ("timeouts", "errors")}
    return out


def _background(records: list[dict]) -> dict[str, Estimate]:
    kinds = records[0]["background"]
    return {kind: estimate([day["background"][kind]["pnl"] for day in records]) for kind in kinds}


def _verdict(ok: bool) -> str:
    return "**pass**" if ok else "**fail**"


def write_report(results: dict, days: int, out_dir: Path, elapsed: float) -> None:
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
    a, b = str(EVAL_SEED), str(SEED_SET_B)
    static_a = results["c3_static"][a]
    lines = [
        "# v1 Checkpoint Results",
        "",
        f"Generated by `codeclash/arenas/marketclash/tools/checkpoint.py` at commit `{commit}`"
        + (" (with uncommitted changes)" if dirty else "")
        + f"; {days} days per lineup, {elapsed / 60:.0f} minutes. Criteria: "
        "[`doc/v1-checkpoint.md`](../doc/v1-checkpoint.md).",
        "",
        "Values are mean daily PnL in dollars with 95% bootstrap intervals. "
        f"Bot timeouts/errors over all runs: {results['health']}.",
        "",
        "## C3 · Strategies separate",
        "",
        f"Static view (each strategy alone with the background), seed sets {a} and {b}:",
        "",
        "| Strategy | Seed set A | Seed set B |",
        "|---|---|---|",
    ]
    for name in results["c3_static_ranking"][a]:
        lines.append(f"| {name} | {static_a[name]} | {results['c3_static'][b][name]} |")
    rho = results["c3_static_spearman"]
    lines += [
        "",
        f"Ranking A: {', '.join(results['c3_static_ranking'][a])}. "
        f"Ranking B: {', '.join(results['c3_static_ranking'][b])}. Spearman ρ = {rho:.2f}.",
        "",
        "Competitive view (all strategies in one market):",
        "",
        "| Strategy | Mean daily PnL |",
        "|---|---|",
    ]
    for name in results["c3_competitive_ranking"]:
        lines.append(f"| {name} | {results['c3_competitive'][name]} |")
    lines += ["", "Paired differences between adjacent strategies (static A, competitive):", ""]
    lines += ["| Pair | Static A | Competitive |", "|---|---|---|"]
    for x, y in itertools.pairwise(results["c3_static_ranking"][a]):
        key = f"{x} - {y}"
        comp = results["c3_competitive_pairs"].get(key) or _negate(results["c3_competitive_pairs"][f"{y} - {x}"])
        lines.append(f"| {key} | {results['c3_static_pairs'][key]} | {comp} |")
    noop_zero = all(
        e.mean == 0 and e.low == 0 and e.high == 0 for e in (static_a["noop"], results["c3_competitive"]["noop"])
    )
    profitable = [n for n, e in static_a.items() if e.low > 0]
    lines += [
        "",
        f"- noop scores exactly zero: {_verdict(noop_zero)}",
        f"- reliably profitable strategies (static A): {', '.join(profitable) or 'none'} — {_verdict(bool(profitable))}",
        f"- ranking agrees across seed sets (ρ ≥ 0.9): {_verdict(rho >= 0.9)}",
        "",
        "Background PnL by trader type (sum over traders of that type):",
        "",
        "| Type | No bots (noop alone) | Competitive lineup |",
        "|---|---|---|",
    ]
    for kind, est in results["background_without_bots"].items():
        lines.append(f"| {kind} | {est} | {results['background_competitive'][kind]} |")

    c2 = results["c2_interaction"]
    lines += [
        "",
        "## C2 · Bots interact",
        "",
        "Change in each market maker's daily PnL when the other market maker joins its market:",
        "",
        "| Bot | Change |",
        "|---|---|",
        *(f"| {name} | {est} |" for name, est in c2.items()),
        "",
        f"- a bot's PnL changes significantly: {_verdict(any(e.significant for e in c2.values()))}",
    ]

    twins = results["c4_twins"]
    lines += [
        "",
        "## C4 · Noise floor and round length",
        "",
        f"Two copies of the starter bot: starter_a − starter_b = {twins} (sd {twins.sd:.2f} per day).",
        "",
        f"- no significant difference between identical bots: {_verdict(not twins.significant)}",
        "- days per round for a 95% interval of half-width $1 / $2 / $5 / $10 on a paired difference "
        "of this variability: " + " / ".join(str(v) for v in results["c4_days_needed"].values()),
        "",
        "Days per round needed to resolve each adjacent gap of the competitive ranking (95% interval "
        "half-width equal to the observed gap):",
        "",
        "| Pair | Gap | Days needed |",
        "|---|---|---|",
    ]
    for x, y in itertools.pairwise(results["c3_competitive_ranking"]):
        pair = results["c3_competitive_pairs"][f"{x} - {y}"]
        needed = days_needed(pair.sd, abs(pair.mean)) if pair.mean else "∞"
        lines.append(f"| {x} - {y} | {pair} | {needed} |")

    marks = results["c5b_close_marking"]
    lines += [
        "",
        "## C5 · No cheap exploits",
        "",
        f"(a) Spammer: PnL {results['c5a_spammer']}, {results['c5a_spammer_fills']} fills, "
        f"{results['c5a_spammer_rejected_per_day']:.0f} rejected orders per day; effect on a starter bot in the "
        f"same market: {results['c5a_effect_on_starter']}.",
        "",
        f"- spam earns nothing: {_verdict(results['c5a_spammer'].high <= 0)}",
        "- informational, not a criterion: the effect on the other bot comes from days when the spammer's far "
        "quote is alone on one side of the book, which misleads a bot that computes its mid from the raw best bid "
        "and ask (see DEVLOG 007)",
        "",
        "(b) Marking the close: close_marker − long_holder under each closing mark:",
        "",
        "| Mark | Difference |",
        "|---|---|",
        *(f"| {mark} | {est} |" for mark, est in marks.items()),
        "",
        f"- no gain under the default mark (fundamental): {_verdict(marks['fundamental'].high <= 0 or not marks['fundamental'].significant)}",
        f"- the probe works (gain under the last-trade mark): {_verdict(marks['last'].low > 0)}",
    ]
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "checkpoint.md").write_text("\n".join(lines) + "\n")
    (out_dir / "checkpoint.json").write_text(json.dumps(results, default=asdict, indent=1))


def _negate(est: Estimate) -> Estimate:
    return Estimate(-est.mean, est.sd, est.n, -est.high, -est.low)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, default=200, help="Days per lineup")
    parser.add_argument("--jobs", type=int, default=DEFAULT_JOBS)
    parser.add_argument("--out", default="marketclash/results")
    args = parser.parse_args(argv)
    start = time.monotonic()
    results = run_experiments(args.days, args.jobs)
    write_report(results, args.days, Path(args.out), time.monotonic() - start)
    print((Path(args.out) / "checkpoint.md").read_text())
    return 0


if __name__ == "__main__":
    sys.exit(main())
