"""Estimate the parameters of proposal P1 (doc/proposals/p1-flow-surprise-market-maker.md).

Market makers under P1 quote around a belief b that moves by theta ticks per share of unexpected net
taker flow, s_t = f_t - rho * f_(t-1). Both parameters come from micro-level relations, never from
the validation checks:
- rho is the lag-1 autocorrelation of per-step net taker flow, pooled within days;
- theta is the least-squares slope of the dealers' pricing error on the surprise,
  Cov(F_t - b_t, s_t) / Var(s_t). Here b_t is the belief the dealers quote around during step t (the
  reference price when they do not learn), and F_t is the fundamental.

A rational dealer's theta is the slope in the market it is part of: the fixed point of
theta -> (slope estimated in the market that uses theta). The proposal's method, `--method iterate`,
re-estimates in the market that uses the previous estimates; on the development seeds it oscillates
with growing amplitude and does not converge. The amended default, `--method bisect`, finds the same
fixed point by bisection. Background-only days on development seeds from FIT_SEED, apart from the
development scorecards (5,000,000).

The bisection's upper end is the v1 estimate, which can lie below THETA_LOW in other markets (some
held-out candidates). With `--scan`, used by heldout_markets.py from its amendment 1 on, such a failed
bracket falls back to doubling theta from THETA_LOW, up to THETA_MAX, until the excess turns
negative. A bracket that holds is unchanged by `--scan`.

    python codeclash/arenas/marketclash/tools/fit_flow_learning.py --out logs/p1
"""

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
sys.path.insert(0, str(TOOLS_DIR.parent / "runtime"))

from market.background import DEFAULT_BACKGROUND  # noqa: E402
from market.orderbook import BUY  # noqa: E402
from market.simulation import TradingDay  # noqa: E402
from validate_market import N_STEPS, acf_at  # noqa: E402

FIT_SEED = 5_500_000
TOLERANCE = 0.10
MAX_ITERATIONS = 5
THETA_LOW = 0.05
"""Lower end of the bisection bracket: dealers that barely learn (theta = 0 switches P1 off)."""
THETA_MAX = 6.4
"""Upper limit of the fallback scan (--scan)."""


def market_params(theta: float, rho: float, base: dict | None = None) -> dict | None:
    """`base` (other market parameters) with P1's dealer parameters added; theta = 0 leaves P1 off."""
    params = json.loads(json.dumps(base or {}))
    if theta != 0:
        params.setdefault("traders", {}).setdefault("mm", {}).update({"belief_impact": theta, "flow_persistence": rho})
    return params or None


def fit_day(seed: int, theta: float, rho: float, background: str | None = None, base: dict | None = None) -> dict:
    """Per-step net taker flow, fundamental and the first market maker's quoting anchor."""
    day = TradingDay(
        {},
        seed=seed,
        n_steps=N_STEPS,
        background_spec=background or DEFAULT_BACKGROUND,
        reveal_fundamental=True,
        market_params=market_params(theta, rho, base),
    )
    dealer = next(t for t in day.background if t.kind == "mm")
    anchors = []
    decide = dealer.decide

    def logged(state, position, open_orders):
        actions = decide(state, position, open_orders)
        anchors.append(state.reference if dealer.belief is None else dealer.belief)
        return actions

    dealer.decide = logged
    log = day.run()
    flow = np.zeros(N_STEPS)
    for step, _, qty, aggressor in log["trades"]:
        flow[step] += qty if aggressor == BUY else -qty
    return {"flow": flow, "fundamental": np.array(log["fundamental"]), "anchor": np.array(anchors)}


def estimate(days: list[dict]) -> dict:
    rho = acf_at([d["flow"] for d in days], (1,))[0]
    surprise = np.concatenate([d["flow"][1:] - rho * d["flow"][:-1] for d in days])
    error = np.concatenate([d["fundamental"][1:] - d["anchor"][1:] for d in days])
    theta = float(np.cov(error, surprise)[0, 1] / surprise.var(ddof=1))
    return {
        "rho": round(float(rho), 4),
        "theta": round(theta, 4),
        "rms_error_ticks": round(float(np.sqrt((error**2).mean())), 2),
    }


def iterate(run, v1: dict) -> tuple[dict, bool, list]:
    """The method of the proposal: re-estimate in the market that uses the previous estimates."""
    records, current = [], v1
    for _ in range(MAX_ITERATIONS):
        used = {"theta": current["theta"], "rho": current["rho"]}
        current = run(used["theta"], used["rho"])
        records.append({"used": used, "estimated": current})
        if all(abs(current[p] - used[p]) <= TOLERANCE * abs(used[p]) for p in ("theta", "rho")):
            return {"theta": current["theta"], "rho": current["rho"]}, True, records
    return {"theta": current["theta"], "rho": current["rho"]}, False, records


def bisect(run, v1: dict, scan: bool = False) -> tuple[dict, bool, list]:
    """Amended method (see the proposal): the same fixed point, found by bisection on theta.

    At each theta, rho is re-estimated until it changes by less than TOLERANCE. The bracket starts at
    THETA_LOW, where dealers barely learn, and at the v1 estimate; it is halved until its width is
    below TOLERANCE times its midpoint. With `scan`, a failed upper end is replaced by the first of
    2, 4, 8, ... times THETA_LOW (up to THETA_MAX) with a negative excess.
    """
    records, state = [], {"rho": v1["rho"]}

    def excess(theta):
        for _ in range(MAX_ITERATIONS):
            used = {"theta": theta, "rho": state["rho"]}
            estimated = run(theta, used["rho"])
            records.append({"used": used, "estimated": estimated})
            state["rho"] = estimated["rho"]
            if abs(estimated["rho"] - used["rho"]) <= TOLERANCE * abs(used["rho"]):
                break
        return estimated["theta"] - theta

    lo, hi = THETA_LOW, v1["theta"]
    if not excess(lo) > 0:
        return {"theta": None, "rho": None}, False, records
    if not 0 > excess(hi):
        if not scan:
            return {"theta": None, "rho": None}, False, records
        hi = None
        while lo * 2 <= THETA_MAX:
            if excess(lo * 2) < 0:
                hi = lo * 2
                break
            lo *= 2
        if hi is None:
            return {"theta": None, "rho": None}, False, records
    while hi - lo > TOLERANCE * (lo + hi) / 2:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if excess(mid) > 0 else (lo, mid)
    theta = round((lo + hi) / 2, 4)
    excess(theta)
    return {"theta": theta, "rho": state["rho"]}, True, records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--method", choices=("iterate", "bisect"), default="bisect")
    parser.add_argument("--scan", action="store_true", help="Fallback scan when the bisection bracket fails")
    parser.add_argument("--background", default=None, help="Background spec, as in run_market.py")
    parser.add_argument("--market-params", default=None, help="Other market parameters: JSON or @path")
    parser.add_argument("--days", type=int, default=200)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    base = None
    if args.market_params:
        text = args.market_params
        base = json.loads(Path(text[1:]).read_text() if text.startswith("@") else text)
    seeds = list(range(FIT_SEED, FIT_SEED + args.days))
    n = len(seeds)
    with ProcessPoolExecutor(args.jobs) as pool:

        def run(theta, rho):
            estimated = estimate(
                list(pool.map(fit_day, seeds, [theta] * n, [rho] * n, [args.background] * n, [base] * n, chunksize=8))
            )
            print(f"theta {theta}, rho {rho}: estimated {estimated}")
            return estimated

        v1 = run(0.0, 0.0)
        if args.method == "iterate":
            final, converged, records = iterate(run, v1)
        else:
            final, converged, records = bisect(run, v1, scan=args.scan)
    result = {
        "method": args.method,
        "scan": args.scan,
        "background": args.background or DEFAULT_BACKGROUND,
        "market_params": base,
        "seeds": [seeds[0], seeds[-1]],
        "v1": v1,
        "converged": converged,
        "final": final,
        "runs": records,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"fit-{args.method}.json").write_text(json.dumps(result, indent=1))
    if converged:
        (args.out / "market_params.json").write_text(json.dumps(market_params(final["theta"], final["rho"], base)))
    print(json.dumps({"converged": converged, "final": final}))
    return 0 if converged else 1


if __name__ == "__main__":
    sys.exit(main())
