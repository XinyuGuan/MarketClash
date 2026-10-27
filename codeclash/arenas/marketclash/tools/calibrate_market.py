"""Grid search for market parameters that reproduce the stylized facts, on calibration seeds only.

The chosen setting must then pass `stylized_facts.py` on the validation seeds, which the search never
sees. Each grid point runs the background-only market and records the stylized-fact checks plus market
quality (spread, tracking of the fundamental, volume).

    python codeclash/arenas/marketclash/tools/calibrate_market.py --days 100 --out calibration.json
"""

import argparse
import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from stylized_facts import CALIBRATION_SEED, analyze, simulate  # noqa: E402

GRID = {
    "flow_impact": [0.0, 0.5, 1.0, 2.0, 3.0],
    "flow_half_life": [5.0, 20.0],
    "activity_sd": [0.0, 0.5, 0.8],
}


def market_params(flow_impact: float, flow_half_life: float, activity_sd: float) -> dict:
    return {
        "traders": {"mm": {"flow_impact": flow_impact, "flow_half_life": flow_half_life}},
        "activity": {"sd": activity_sd, "half_life": 200.0},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, default=100)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    rows = json.loads(args.out.read_text()) if args.out.exists() else []
    done = {json.dumps(r["point"], sort_keys=True) for r in rows}
    for values in itertools.product(*GRID.values()):
        point = dict(zip(GRID, values, strict=True))
        if json.dumps(point, sort_keys=True) in done:
            continue
        params = market_params(**point)
        result = analyze(simulate(args.days, CALIBRATION_SEED, ["--market-params", json.dumps(params)]))
        rows.append({"point": point, "params": params, "result": result})
        args.out.write_text(json.dumps(rows, indent=1))
        passed = sum(result["checks"].values())
        print(
            f"{point}: {passed}/5 | acf(r)[0:3] {result['return_acf'][:3]} | acf(|r|)[4:10] min "
            f"{min(result['abs_return_acf'][4:]):.3f} | kurt10 {result['excess_kurtosis_by_horizon'][10]} | "
            f"tail {result['tail_index']} | vv {result['volume_volatility_corr']} | spread {result['spread_mean']} | "
            f"|mid-F| {result['mean_abs_mid_minus_fundamental']}",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
