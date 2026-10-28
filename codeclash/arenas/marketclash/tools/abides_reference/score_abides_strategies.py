"""Apply checks A2-A4 of the validation protocol to the strategy runs inside ABIDES.

Reads strategies.json from run_rmsc04_strategies.py and applies the same rules as validate_market.py:
- A2: none of the eight public taker strategies earns significantly, with Bonferroni intervals;
- A3: none of the three round trips earns significantly;
- A4: the oracle earns more than the best public strategy.

In ABIDES each added agent changes the latency model, so the same seed is not the same day across
strategies. A4 therefore compares the two strategies unpaired, by bootstrap of the difference of
means, where the MarketClash scorecard pairs days.

    python codeclash/arenas/marketclash/tools/abides_reference/score_abides_strategies.py logs/abides/strategies
"""

import argparse
import json
import random
import statistics
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS_DIR))

from evaluate import bootstrap_ci, estimate  # noqa: E402
from validate_market import LEVEL, MARKET_MAKERS, PUBLIC_TAKERS  # noqa: E402
from zoo import ORACLE, ROUND_TRIPS  # noqa: E402


def unpaired_difference(
    a: list[float], b: list[float], resamples: int = 2000, seed: int = 0
) -> tuple[float, float, float]:
    rng = random.Random(seed)
    diffs = sorted(
        statistics.fmean(rng.choices(a, k=len(a))) - statistics.fmean(rng.choices(b, k=len(b)))
        for _ in range(resamples)
    )
    tail = (1 - LEVEL) / 2
    return (
        statistics.fmean(a) - statistics.fmean(b),
        diffs[int(tail * resamples)],
        diffs[int((1 - tail) * resamples) - 1],
    )


def no_profit(pnl: dict[str, list[float]], names) -> dict:
    level = 1 - (1 - LEVEL) / len(names)
    out = {}
    for name in names:
        low, high = bootstrap_ci(pnl[name], level=level)
        out[name] = {"mean": round(statistics.fmean(pnl[name]), 2), "interval": [round(low, 2), round(high, 2)]}
    return {"level": round(level, 4), "strategies": out, "pass": all(v["interval"][0] <= 0 for v in out.values())}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", type=Path)
    args = parser.parse_args(argv)
    records = json.loads((args.runs / "strategies.json").read_text())
    pnl: dict[str, list[float]] = {}
    for r in records:
        pnl.setdefault(r["strategy"], []).append(r["pnl"])
    public = [n for n in (*PUBLIC_TAKERS, *MARKET_MAKERS) if n in pnl]
    best = max(public, key=lambda n: statistics.fmean(pnl[n]))
    diff, low, high = unpaired_difference(pnl[ORACLE], pnl[best])
    result = {
        "sessions_per_strategy": {n: len(v) for n, v in pnl.items()},
        "A2": no_profit(pnl, PUBLIC_TAKERS),
        "A3": no_profit(pnl, list(ROUND_TRIPS)),
        "A4": {
            "oracle": str(estimate(pnl[ORACLE])),
            "best public": best,
            "best public pnl": str(estimate(pnl[best])),
            "difference (unpaired)": [round(diff, 2), round(low, 2), round(high, 2)],
            "pass": low > 0,
        },
        "all strategies": {n: str(estimate(v)) for n, v in sorted(pnl.items())},
    }
    (args.runs / "score.json").write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
