"""Fit per-symbol P1 dealers from background-only multi-asset days, never bot returns."""

import argparse
import copy
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ARENA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ARENA / "runtime"))

from fit_flow_learning import estimate  # noqa: E402
from market.background import DEFAULT_BACKGROUND  # noqa: E402
from market.multi_asset import MultiAssetTradingDay  # noqa: E402

FIT_SEED = 65_000_000
FIT_DAYS = 64
TOLERANCE = 0.10


def candidate(kind):
    params = json.loads((ARENA / "markets" / f"multi-{kind}-v1.json").read_text())
    params["engine_version"] = "multi-v2"
    for config in params["symbols"].values():
        config["background"] = DEFAULT_BACKGROUND
    return params


def with_dealers(params, theta, rho):
    params = copy.deepcopy(params)
    for symbol, config in params["symbols"].items():
        config.setdefault("traders", {})["mm"] = {
            "belief_impact": float(theta[symbol]),
            "flow_persistence": float(rho[symbol]),
        }
    return params


def fit_day(job):
    params, seed, steps = job
    day = MultiAssetTradingDay({}, seed=seed, n_steps=steps, market_params=params, reveal_fundamental=True)
    anchors = {s: [] for s in day.symbols}
    for symbol in day.symbols:
        dealer = next(t for s, t in day.background if s == symbol and t.kind == "mm")
        decide = dealer.decide

        def logged(state, position, orders, symbol=symbol, dealer=dealer, decide=decide):
            actions = decide(state, position, orders)
            anchors[symbol].append(state.reference if dealer.belief is None else dealer.belief)
            return actions

        dealer.decide = logged
    log = day.run()
    result = {}
    for symbol in day.symbols:
        flow = np.zeros(steps)
        for step, _, qty, aggressor in log["trades"][symbol]:
            flow[step] += qty if aggressor == "buy" else -qty
        result[symbol] = {
            "flow": flow,
            "fundamental": np.array(log["fundamental"][symbol]),
            "anchor": np.array(anchors[symbol]),
        }
    return result


def fit(params, *, days=FIT_DAYS, seed=FIT_SEED, jobs=4, steps=1000, out):
    """Vector bisection: books have no cross-asset traders during background-only fitting."""
    if out.exists() and any(out.iterdir()):
        raise ValueError("Fit output already exists; preserve it and use a new directory")
    out.mkdir(parents=True, exist_ok=True)
    symbols = sorted(params["symbols"])
    records = []
    rho = dict.fromkeys(symbols, 0.0)
    with ProcessPoolExecutor(jobs) as pool:

        def run(theta, settle_rho=True):
            nonlocal rho
            for _ in range(5 if settle_rho else 1):
                used_rho = dict(rho)
                configured = with_dealers(params, theta, used_rho)
                samples = list(pool.map(fit_day, [(configured, seed + i, steps) for i in range(days)], chunksize=2))
                estimates = {s: estimate([day[s] for day in samples]) for s in symbols}
                if not all(np.isfinite(v[k]) for v in estimates.values() for k in ("theta", "rho")):
                    raise ValueError("Non-finite flow fit")
                rho = {s: estimates[s]["rho"] for s in symbols}
                records.append({"theta": dict(theta), "rho": used_rho, "estimated": estimates})
                (out / "fit-iterations.json").write_text(json.dumps(records, indent=2) + "\n")
                print(f"iteration {len(records)}: {estimates}", flush=True)
                if all(abs(rho[s] - used_rho[s]) <= max(0.005, TOLERANCE * abs(rho[s])) for s in symbols):
                    break
            return {s: estimates[s]["theta"] - theta[s] for s in symbols}

        run(dict.fromkeys(symbols, 0.0), settle_rho=False)
        lo = dict.fromkeys(symbols, 0.05)
        hi = {s: max(0.1, records[-1]["estimated"][s]["theta"]) for s in symbols}
        if any(v <= 0 for v in run(lo).values()):
            raise ValueError("P1 lower bracket failed; record failure instead of selecting parameters by PnL")
        for _ in range(8):
            excess = run(hi)
            if all(v < 0 for v in excess.values()):
                break
            hi = {s: hi[s] * 2 if excess[s] >= 0 else hi[s] for s in symbols}
        else:
            raise ValueError("P1 upper bracket failed")
        for _ in range(20):
            mid = {s: (lo[s] + hi[s]) / 2 for s in symbols}
            if all(hi[s] - lo[s] <= TOLERANCE * mid[s] for s in symbols):
                break
            excess = run(mid)
            for s in symbols:
                if excess[s] > 0:
                    lo[s] = mid[s]
                else:
                    hi[s] = mid[s]
        else:
            raise ValueError("P1 bisection did not converge")
        theta = {s: round((lo[s] + hi[s]) / 2, 4) for s in symbols}
        run(theta)
    result = {
        "method": "per-symbol background-only P1 vector bisection",
        "days": days,
        "seeds": [seed, seed + days - 1],
        "steps": steps,
        "tolerance": TOLERANCE,
        "base": params,
        "theta": theta,
        "rho": rho,
        "iterations": records,
    }
    (out / "fit.json").write_text(json.dumps(result, indent=2) + "\n")
    fitted = with_dealers(params, theta, rho)
    (out / "market.json").write_text(json.dumps(fitted, indent=2) + "\n")
    return fitted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=("pair", "basket"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--days", type=int, default=FIT_DAYS)
    parser.add_argument("--seed", type=int, default=FIT_SEED)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    fit(candidate(args.kind), days=args.days, seed=args.seed, jobs=args.jobs, out=args.out)


if __name__ == "__main__":
    main()
