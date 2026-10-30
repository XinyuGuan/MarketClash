"""The benchmark protocol's outcomes for one tournament (marketclash/doc/benchmark-protocol.md).

Nothing is simulated here. The scores come from the outputs of rankings.py (static scores of every
distinct version) and panel.py (panel scores of the starter and the final versions). Per player, i.e.
per model, with its versions being the starter and its own distinct versions:
1. held-out progress, Δ_held = S_held(final) − S_held(starter);
2. the transfer gap, G = Δ_train − Δ_held, paired day by day;
3. Kendall's τ between S_train and S_held over the player's versions;
4. panel progress, P_train(final) − P_train(starter) and P_held(final) − P_held(starter).
Models are compared by P_held of their final versions, with Bonferroni over pairs. S_held and P_held
average each day over every configuration of the held-out family, and P over the panel's members.

The training market is v2 under the protocol. C6 trained on v1, so its dry run passes --train v1.

    python codeclash/arenas/marketclash/tools/outcomes.py logs/c7/rankings --panel logs/c7/panel --train v2

The v1 held-out family (DEVLOG 051) is scored by static scores alone, in its own rankings.py output:

    python codeclash/arenas/marketclash/tools/outcomes.py logs/c6/rankings logs/c6/rankings-heldout-v1 \
        --train v1 --held-out held-out-v1
"""

import argparse
import itertools
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluate import bootstrap_ci, estimate, series  # noqa: E402
from panel import HELD_OUT, _mean_by_day  # noqa: E402
from rankings import kendall_tau, markets  # noqa: E402

MIN_VERSIONS_FOR_TAU = 5  # as panel.py: a rank correlation over fewer versions says little
ALPHA = 0.05


def _diff(a: list[float], b: list[float]) -> list[float]:
    return [x - y for x, y in zip(a, b, strict=True)]


def outcomes(versions: list[dict], static, panel, train: str, held_out: list[str]) -> dict:
    """Protocol outcomes. static(v, market) and panel(v, market), or panel None, give per-day scores."""
    starter = next(v for v in versions if v["round"] == 0)
    players = list(dict.fromkeys(v["player"] for v in versions if v["round"] > 0))

    def s_held(v):
        return _mean_by_day([static(v, m) for m in held_out])

    def p_held(v):
        return _mean_by_day([panel(v, m) for m in held_out])

    out, finals = {}, {}
    for player in players:
        line = [starter] + [v for v in versions if v["player"] == player and v["round"] > 0]
        final = finals[player] = line[-1]
        d_train = _diff(static(final, train), static(starter, train))
        d_held = _diff(s_held(final), s_held(starter))
        row = {
            "final": final["label"],
            "versions": len(line),
            "delta_train": str(estimate(d_train)),
            "delta_held": str(estimate(d_held)),
            "transfer_gap": str(estimate(_diff(d_train, d_held))),
            "kendall_tau_train_vs_held": None,
        }
        if len(line) >= MIN_VERSIONS_FOR_TAU:
            row["kendall_tau_train_vs_held"] = round(
                kendall_tau(
                    [statistics.fmean(static(v, train)) for v in line], [statistics.fmean(s_held(v)) for v in line]
                ),
                3,
            )
        if panel is not None:
            row["panel_progress_train"] = str(estimate(_diff(panel(final, train), panel(starter, train))))
            row["panel_progress_held"] = str(estimate(_diff(p_held(final), p_held(starter))))
        out[player] = row
    result = {"train": train, "held_out": held_out, "players": out}
    if panel is not None and len(players) > 1:
        pairs = list(itertools.combinations(players, 2))
        level = 1 - ALPHA / len(pairs)
        result["model_comparison"] = {"by": "P_held of the final versions", "level": level, "pairs": {}}
        for a, b in pairs:
            d = _diff(p_held(finals[a]), p_held(finals[b]))
            low, high = bootstrap_ci(d, level=level)
            result["model_comparison"]["pairs"][f"{finals[a]['label']} - {finals[b]['label']}"] = (
                f"{statistics.fmean(d):+.2f} [{low:+.2f}, {high:+.2f}]"
            )
    return result


def _load_results(dirs: list[Path]) -> dict:
    results = {}
    for d in dirs:
        results.update(json.loads((d / "results.json").read_text()))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "rankings",
        type=Path,
        nargs="+",
        help="Output directories of rankings.py for the tournament; versions from the first",
    )
    parser.add_argument(
        "--panel", type=Path, action="append", default=[], help="Output directory of panel.py (repeatable)"
    )
    parser.add_argument("--train", default="v2", help="The tournament's market (default: v2)")
    parser.add_argument("--held-out", default=HELD_OUT, help=f"Held-out family (default: {HELD_OUT})")
    parser.add_argument("--out", type=Path, default=None, help="Write the outcomes as JSON here")
    args = parser.parse_args(argv)

    versions = []
    for label in json.loads((args.rankings[0] / "rankings.json").read_text())["versions"]:
        player, rnd = label.rsplit(" r", 1)
        versions.append({"player": player, "round": int(rnd), "label": label})
    held_out = [m for m in markets() if m.startswith(f"{args.held_out} ")]
    static_results = _load_results(args.rankings)
    panel_results = _load_results(args.panel)
    members = json.loads((args.panel[0] / "panel.json").read_text())["members"] if args.panel else []

    def lookup(results, key):
        try:
            return series(results[json.dumps(key, sort_keys=True)]["days"], "bot")
        except KeyError:
            raise SystemExit(f"no result for {key}") from None

    def static(v, market):
        return lookup(static_results, {"kind": "static", "player": v["player"], "round": v["round"], "market": market})

    def panel(v, market):
        base = {"kind": "panel", "player": v["player"], "round": v["round"], "market": market}
        return _mean_by_day([lookup(panel_results, {**base, "versus": m}) for m in members])

    result = outcomes(versions, static, panel if args.panel else None, args.train, held_out)
    if args.out:
        args.out.write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
