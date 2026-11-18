"""Do the same frozen programs keep their order when the setting changes?

Ranks the starter and the 12 final versions of the given tournaments by static score (each alone
with the background, on the evaluation days) in v1, v2, every configuration of H and every
configuration of H_v1, and compares the rankings with Kendall's tau-b. A matched twin is a
configuration of H_v1 whose candidate is also in H: the two share every parameter and differ only in
mechanisms. The test-retest of the same programs on new days (retest.py) is the noise floor.
Nothing is simulated here; it reads the outputs of rankings.py.

    python codeclash/arenas/marketclash/tools/cross_setting.py logs/c6 logs/c7 logs/c8 logs/c9 logs/c10 \
        logs/c11 --retest logs/retest/retest.json --out marketclash/results/cross-setting
"""

import argparse
import itertools
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rankings import kendall_tau  # noqa: E402


def static_means(results: Path) -> dict[tuple[str, int, str], float]:
    out = {}
    for entry in json.loads(results.read_text()).values():
        job = entry["job"]
        if job["kind"] == "static":
            out[job["player"], job["round"], job["market"]] = statistics.fmean(
                day["bots"]["bot"]["pnl"] for day in entry["days"]
            )
    return out


def table(runs: list[Path]) -> dict[str, dict[str, float]]:
    """Bot label -> market -> mean daily static PnL, for the starter and each run's final versions."""
    out: dict[str, dict[str, float]] = {}
    for run in runs:
        means = static_means(run / "rankings" / "results.json")
        heldout = run / "rankings-heldout-v1" / "results.json"
        if heldout.exists():
            means |= static_means(heldout)
        outcomes = run / "outcomes.json"
        if outcomes.exists():
            players = json.loads(outcomes.read_text())["players"]
            finals = {p: int(row["final"].rsplit(" r", 1)[1]) for p, row in players.items()}
        else:
            # rankings.py evaluates distinct versions; use the last scored version per player.
            finals = {p: max(r for player, r, _ in means if player == p) for p, _, _ in means}
        for (player, rnd, market), x in means.items():
            if rnd == 0:
                out.setdefault("starter", {})[market] = x
            elif finals.get(player) == rnd:
                out.setdefault(f"{run.name} {player.removeprefix('deepseek-')} r{rnd}", {})[market] = x
    return out


def flips(x: list[float], y: list[float]) -> float:
    pairs = list(itertools.combinations(range(len(x)), 2))
    return sum((x[i] - x[j]) * (y[i] - y[j]) < 0 for i, j in pairs) / len(pairs)


def compare(name: str, pairs: list[tuple[list[float], list[float]]]) -> dict:
    taus = [kendall_tau(x, y) for x, y in pairs]
    shares = [flips(x, y) for x, y in pairs]
    return {
        "comparison": name,
        "pairs": len(pairs),
        "tau_mean": round(statistics.fmean(taus), 3),
        "tau_min": round(min(taus), 3),
        "tau_max": round(max(taus), 3),
        "flips_mean": round(statistics.fmean(shares), 3),
        "flips_max": round(max(shares), 3),
        "taus": [round(t, 3) for t in taus],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", type=Path, nargs="+", help="Scored tournament directories, such as logs/c6")
    parser.add_argument("--retest", type=Path, help="retest.json from retest.py, for the noise floor and v1 vs v2")
    parser.add_argument("--out", type=Path, required=True, help="Output path without extension (.json and .md)")
    parser.add_argument("--markets", help="Compare every pair of these named markets; use for multi-asset runs")
    args = parser.parse_args(argv)
    scores = table(args.runs)
    bots = sorted(scores)
    markets = sorted(set.intersection(*(set(v) for v in scores.values())))
    h = [m for m in markets if m.startswith("held-out ")]
    hv1 = [m for m in markets if m.startswith("held-out-v1 ")]
    twins = [(m, m.replace("held-out ", "held-out-v1 ")) for m in h if m.replace("held-out ", "held-out-v1 ") in hv1]

    def col(m: str) -> list[float]:
        return [scores[b][m] for b in bots]

    def avg(ms: list[str]) -> list[float]:
        return [statistics.fmean(scores[b][m] for m in ms) for b in bots]

    rows = []
    if args.retest:
        retest = json.loads(args.retest.read_text())
        for market, m in retest["markets"].items():
            rows.append(
                {
                    "comparison": f"same setting ({market}), two blocks of new days",
                    "pairs": retest["blocks"] * (retest["blocks"] - 1) // 2,
                    "tau_mean": m["kendall_tau_between_blocks"]["mean"],
                    "tau_min": m["kendall_tau_between_blocks"]["min"],
                    "tau_max": m["kendall_tau_between_blocks"]["max"],
                    "flips_mean": m["share_of_pairs_flipped"]["mean"],
                    "flips_max": m["share_of_pairs_flipped"]["max"],
                    "taus": m["kendall_tau_between_blocks"]["all"],
                }
            )
    if args.markets:
        chosen = args.markets.split(",")
        if len(set(chosen)) < 2 or any(m not in markets for m in chosen):
            parser.error("Choose at least two distinct markets scored for every program")
        rows += [compare(f"{a} vs {b}", [(col(a), col(b))]) for a, b in itertools.combinations(chosen, 2)]
    else:
        if not {"v1", "v2"}.issubset(markets) or not h or not hv1:
            parser.error("Use --markets to compare non-legacy market sets")
        rows += [
            compare("v1 vs v2", [(col("v1"), col("v2"))]),
            compare(
                "H configuration vs H configuration (parameters differ)", list(itertools.combinations(map(col, h), 2))
            ),
            compare(
                "H_v1 configuration vs H_v1 configuration (parameters differ)",
                list(itertools.combinations(map(col, hv1), 2)),
            ),
            compare("matched twins (mechanisms differ)", [(col(a), col(b)) for a, b in twins]),
            compare("H configuration vs H_v1 configuration (both differ)", [(col(a), col(b)) for a in h for b in hv1]),
            compare("v1 vs H_v1 average (same mechanisms)", [(col("v1"), avg(hv1))]),
            compare("v2 vs H average (same mechanisms)", [(col("v2"), avg(h))]),
            compare("v2 vs H_v1 average (other mechanisms)", [(col("v2"), avg(hv1))]),
            compare("v1 vs H average (other mechanisms)", [(col("v1"), avg(h))]),
        ]
    result = {"bots": bots, "h": h, "h_v1": hv1, "matched_twins": len(twins), "comparisons": rows}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_suffix(".json").write_text(json.dumps(result, indent=1))
    lines = [
        "# Ranking Agreement Across Settings",
        "",
        f"The starter and {len(bots) - 1} final versions, ranked by static score. "
        + (
            f"Selected markets: {args.markets}. "
            if args.markets
            else f"H has {len(h)} configurations, H_v1 {len(hv1)}, of which {len(twins)} are matched twins of H's. "
        )
        + "Kendall's tau-b between two rankings, and the share of bot pairs whose order flips.",
        "",
        "| Comparison | Pairs of rankings | τ mean (lowest) | Pairs flipped, mean (highest) |",
        "|---|---|---|---|",
    ]
    for r in rows:
        tau = f"{r['tau_mean']:+.2f}" + (f" ({r['tau_min']:+.2f})" if r["pairs"] > 1 else "")
        flip = f"{r['flips_mean']:.0%}" + (f" ({r['flips_max']:.0%})" if r["pairs"] > 1 else "")
        lines.append(f"| {r['comparison']} | {r['pairs']} | {tau} | {flip} |")
    args.out.with_suffix(".md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
