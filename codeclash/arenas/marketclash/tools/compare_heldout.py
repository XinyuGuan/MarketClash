"""Each final version's held-out progress in H and in H_v1 (DEVLOG 051), from static scores alone.

For every tournament, given as its log directory and training market, reads the outputs of
rankings.py for H (<log>/rankings) and for H_v1 (<log>/rankings-heldout-v1). Per player it reports
Δ_held and τ over H, over all of H_v1, over the configurations of H_v1 whose candidate is also in H
("matched") and over the rest ("unmatched"), and how many configurations of H and H_v1 the final
version is significantly better or worse than the starter in. Nothing is simulated here.

    python codeclash/arenas/marketclash/tools/compare_heldout.py logs/c6:v1 logs/c7:v2 --out compare.json
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluate import series  # noqa: E402
from outcomes import _load_results, outcomes  # noqa: E402
from rankings import markets  # noqa: E402

ESTIMATE = re.compile(r"([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]")


def _sign(estimate: str) -> str:
    _, low, high = map(float, ESTIMATE.match(estimate).groups())
    return "better" if low > 0 else "worse" if high < 0 else "ns"


def families() -> dict[str, list[str]]:
    held_out = [m for m in markets() if m.startswith("held-out ")]
    held_out_v1 = [m for m in markets() if m.startswith("held-out-v1 ")]
    in_h = {m.split()[-1] for m in held_out}
    return {
        "H": held_out,
        "H_v1": held_out_v1,
        "H_v1 matched": [m for m in held_out_v1 if m.split()[-1] in in_h],
        "H_v1 unmatched": [m for m in held_out_v1 if m.split()[-1] not in in_h],
    }


def compare(log: Path, train: str) -> dict:
    dirs = [log / "rankings", log / "rankings-heldout-v1"]
    versions = []
    for label in json.loads((dirs[0] / "rankings.json").read_text())["versions"]:
        player, rnd = label.rsplit(" r", 1)
        versions.append({"player": player, "round": int(rnd), "label": label})
    results = _load_results(dirs)

    def static(v, market):
        key = {"kind": "static", "player": v["player"], "round": v["round"], "market": market}
        return series(results[json.dumps(key, sort_keys=True)]["days"], "bot")

    final_minus_starter = {}
    for d in dirs:
        final_minus_starter.update(json.loads((d / "rankings.json").read_text())["final_minus_starter"])
    players = {}
    for name, family in families().items():
        for player, row in outcomes(versions, static, None, train, family)["players"].items():
            line = players.setdefault(player, {"final": row["final"], "delta_train": row["delta_train"]})
            line[name] = {
                "delta_held": row["delta_held"],
                "kendall_tau_train_vs_held": row["kendall_tau_train_vs_held"],
            }
            if name in ("H", "H_v1"):
                counts = {"better": 0, "worse": 0, "ns": 0}
                for m in family:
                    counts[_sign(final_minus_starter[m][player])] += 1
                line[name]["configurations"] = counts
    return {"train": train, "players": players}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tournaments", nargs="+", help="<log directory>:<training market>, e.g. logs/c6:v1")
    parser.add_argument("--out", type=Path, default=None, help="Write the comparison as JSON here")
    args = parser.parse_args(argv)
    result = {}
    for item in args.tournaments:
        log, train = item.rsplit(":", 1)
        result[Path(log).name] = compare(Path(log), train)
    if args.out:
        args.out.write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
