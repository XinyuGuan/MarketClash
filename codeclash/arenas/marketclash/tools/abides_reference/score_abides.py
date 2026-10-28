"""Score exported ABIDES sessions with MarketClash's validation statistics.

Reads the sessions written by run_rmsc04.py and turns each into a MarketClash day record:
- mids on the 1,000-step grid;
- fills with taker and maker types;
- orders with their exits (filled, cancelled, left at the close).

It then applies the statistics of validate_market.py, so the definitions are identical to those of
the MarketClash scorecards. These are A1 and the labelled Tier B facts, with day-bootstrap intervals,
plus the unlabelled reports and Tier C. The strategy checks (A2-A5) need strategies running inside
ABIDES and are not part of this script.

    python codeclash/arenas/marketclash/tools/abides_reference/score_abides.py logs/abides/rmsc04 --out logs/abides/rmsc04-score
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np

TOOLS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS_DIR))
sys.path.insert(0, str(TOOLS_DIR.parent / "runtime"))

from diagnose_market import _acf, _mids, horizon_acf, lifecycle, sign_decomposition  # noqa: E402
from validate_market import (  # noqa: E402
    A1_BAND,
    IMPACT_EXPONENT_RANGE,
    POSITIVE,
    SIGN_LAGS,
    TAIL_INDEX_RANGE,
    bootstrap,
    classify,
    core_stats,
    maker_markouts,
)

N_STEPS = 1000


def day_record(session: dict) -> dict:
    kind = {int(k): v for k, v in session["kind"].items()}
    prices = [[b, a, None] for b, a in zip(session["bids"], session["asks"], strict=True)]
    fills = sorted(session["fills"], key=lambda f: f["step"])
    orders = {int(k): v for k, v in session["orders"].items()}

    # Order lifecycle: limit orders that trade on arrival, and how resting orders leave the book.
    traded_on_arrival = {f["taker_order"] for f in fills}
    remaining = {oid: o["qty"] for oid, o in orders.items()}
    for f in fills:
        if f["taker_order"] in remaining:
            remaining[f["taker_order"]] -= f["qty"]
    exits, done = [], set()
    events = [(f["step"], "fill", f["maker_order"], f["qty"]) for f in fills]
    events += [(c["step"], "cancel", c["order"], 0) for c in session["cancels"] if c["type"] == "CANCEL"]
    for step, what, oid, qty in sorted(events, key=lambda e: e[0]):
        if oid not in orders or oid in done:
            continue
        if what == "fill":
            remaining[oid] -= qty
            if remaining[oid] > 0:
                continue
        exits.append((kind[orders[oid]["agent"]], what, step - orders[oid]["step"]))
        done.add(oid)
    for oid, o in orders.items():
        if oid not in done and remaining[oid] > 0:  # still resting at the close
            exits.append((kind[o["agent"]], "close", N_STEPS - o["step"]))

    taker_orders = [f["taker_order"] for f in fills]
    ids = np.array(taker_orders)
    first = np.r_[True, ids[1:] != ids[:-1]] if ids.size else np.zeros(0, bool)
    signs = [f["sign"] for f in fills]
    quoted = [(b, a) for b, a in zip(session["bids"], session["asks"], strict=True)]
    fundamental = session["fundamental"]
    fundamental = [fundamental[0] if v is None else v for v in fundamental]
    return {
        "seed": session["seed"],
        "mids": _mids(prices),
        "fundamental": fundamental,
        "jumps": [],
        "signs": signs,
        "order_signs": np.array(signs)[first].tolist(),
        "takers": [f["taker"] for f in fills],
        "kinds": [kind[f["taker"]] for f in fills],
        "taker_orders": taker_orders,
        "maker_kinds": [kind[f["maker"]] for f in fills],
        "fill_step": [f["step"] for f in fills],
        "fill_price": [f["price"] for f in fills],
        "fill_qty": [f["qty"] for f in fills],
        "exits": exits,
        "incoming": [(kind[o["agent"]], True, oid in traded_on_arrival) for oid, o in orders.items()],
        "empty_side": sum(b is None or a is None for b, a in quoted) / N_STEPS,
        "wide_spread": sum(b is not None and a is not None and a - b > 30 for b, a in quoted) / N_STEPS,
        "spreads": [a - b for b, a in quoted if b is not None and a is not None],
        "self_trades": sum(f["maker"] == f["taker"] for f in fills),
        "net_cash": session["net_cash"],
        "net_shares": session["net_shares"],
        "background_pnl": session["background_pnl"],
    }


def score(days: list[dict]) -> dict:
    core = bootstrap(days, core_stats)
    acfs = {k: [round(v, 3) for v in interval] for k, interval in core.items() if k.startswith("acf")}
    worst = max(acfs.items(), key=lambda kv: max(abs(kv[1][1]), abs(kv[1][2])))
    labelled = {}
    references = {
        "excess kurtosis": POSITIVE,
        "tail index": TAIL_INDEX_RANGE,
        "|r| acf lag=1": POSITIVE,
        "|r| acf lag=5": POSITIVE,
        "|r| acf lag=10": POSITIVE,
        "volume-volatility corr": POSITIVE,
        "conditional kurtosis": POSITIVE,
        **{f"sign acf lag={k}": POSITIVE for k in SIGN_LAGS},
    }
    for key, reference in references.items():
        value, low, high = core[key]
        labelled[key] = {
            "value": round(value, 3),
            "interval": [round(low, 3), round(high, 3)],
            "label": classify(low, high, reference),
        }
    gaps = [np.asarray(d["mids"]) - np.asarray(d["fundamental"]) for d in days]
    gap_acf = _acf(gaps, 400)
    below = np.nonzero(gap_acf < 0.5)[0]
    spreads = np.concatenate([d["spreads"] for d in days])
    split = sign_decomposition(days, per_order=True)["by_lag"][10]
    return {
        "days": len(days),
        "A1": {
            "pass": all(-A1_BAND < low and high < A1_BAND for _, low, high in acfs.values()),
            "furthest from zero": worst,
            "measured": acfs,
        },
        "A6 accounting": {
            "days with self-trades": sum(d["self_trades"] > 0 for d in days),
            "days where shares do not sum to zero": sum(d["net_shares"] != 0 for d in days),
            "days where cash does not sum to zero": sum(d["net_cash"] != 0 for d in days),
        },
        "A7 two-sided": round(1 - float(np.mean([d["empty_side"] for d in days])), 4),
        "tier_b": labelled,
        "B7 reference range (not measured here)": IMPACT_EXPONENT_RANGE,
        "B6 split at lag 10": {k: v for k, v in split.items() if k != "per_type"},
        "B9 gap": {
            "rms_ticks": round(float(np.sqrt(np.mean(np.concatenate(gaps) ** 2))), 2),
            "half_life_steps": int(below[0] + 1) if below.size else None,
        },
        "B10 spread": {
            "median": float(np.median(spreads)),
            "mean": round(float(spreads.mean()), 2),
            "share_1_tick": round(float((spreads == 1).mean()), 3),
        },
        "B11 lifecycle": lifecycle(days),
        "B12 makers' realized spread": maker_markouts(days),
        "B15 horizon profile": horizon_acf(days, "mids"),
        "fundamental horizon profile": horizon_acf(days, "fundamental"),
        "B16 background PnL per day ($)": {
            k: round(float(np.mean([d["background_pnl"].get(k, 0.0) for d in days])), 2)
            for k in sorted({k for d in days for k in d["background_pnl"]})
        },
        "taker fills by type": {
            k: round(float(np.mean([sum(x == k for x in d["kinds"]) for d in days])), 1)
            for k in sorted({k for d in days for k in d["kinds"]})
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sessions", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    paths = sorted(args.sessions.glob("session_*.json"))
    days = [day_record(json.loads(p.read_text())) for p in paths]
    result = json.loads(json.dumps(score(days), default=float))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "score.json").write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
