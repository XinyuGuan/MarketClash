"""Run ABIDES's standard RMSC04 configuration and export each session for MarketClash's metrics.

Runs under ABIDES's own environment, not MarketClash's: abides-jpmc-public at commit f9cbe51 with
its pinned dependencies (README.md in this directory). ABIDES is imported, not copied. The
configuration is build_config's default (09:30-10:00, 1,000 noise, 102 value, 2 market-maker and 12
momentum agents), and only the seed changes.

Each session is mapped onto MarketClash's day of N_STEPS steps: the 30-minute session becomes 1,000
steps of 1.8 s. Mid prices and the fundamental are sampled on that grid (last value at or before each
grid time); fills, orders and their exits are kept with their step. Prices are in cents, which play
the role of MarketClash's ticks. score_abides.py turns the export into MarketClash's day records.

    third_party/abides-env/bin/python -I run_rmsc04.py --sessions 200 --out logs/abides/rmsc04
"""

import argparse
import json
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from abides_core import abides
from abides_markets.configs import rmsc04

N_STEPS = 1000
SYMBOL = "ABM"
SEED = 20_000_000
"""Seeds of the reference sessions; MarketClash's own seed ranges are not involved."""

KINDS = {
    "ExchangeAgent": "exchange",
    "NoiseAgent": "noise",
    "ValueAgent": "value",
    "AdaptiveMarketMakerAgent": "mm",
    "MomentumAgent": "momentum",
}


def _on_grid(times: np.ndarray, values: list, grid: np.ndarray) -> list:
    """Last value at or before each grid time (None before the first)."""
    idx = np.searchsorted(times, grid, side="right") - 1
    return [values[i] if i >= 0 else None for i in idx]


def session(seed: int) -> dict:
    config = rmsc04.build_config(seed=seed, stdout_log_level="WARNING")
    end_state = abides.run(config)
    agents = end_state["agents"]
    exchange = agents[0]
    book = exchange.order_books[SYMBOL]
    oracle = config["custom_properties"]["oracle"]
    open_, close = exchange.mkt_open, exchange.mkt_close
    step_ns = (close - open_) / N_STEPS
    grid = open_ + step_ns * (np.arange(N_STEPS) + 1)  # end of each step

    l1 = book.get_L1_snapshots()
    times = np.array([row[0] for row in l1["best_bids"]], dtype=float)
    bids = _on_grid(times, [row[1] for row in l1["best_bids"]], grid)
    asks = _on_grid(times, [row[1] for row in l1["best_asks"]], grid)
    flog = oracle.f_log[SYMBOL]
    fundamental = _on_grid(
        np.array([f["FundamentalTime"] for f in flog], dtype=float), [f["FundamentalValue"] for f in flog], grid
    )

    def step_of(t):
        return min(max(int((float(t) - open_) // step_ns), 0), N_STEPS - 1)

    kind = {a.id: KINDS.get(type(a).__name__, type(a).__name__) for a in agents}
    orders, fills, cancels = {}, [], []
    for h in book.history:
        if h["type"] == "LIMIT":
            orders[h["order_id"]] = {
                "agent": h["agent_id"],
                "step": step_of(h["time"]),
                "qty": h["quantity"],
                "price": h["price"],
            }
        elif h["type"] == "EXEC":
            # The record is written from the passive order's point of view: side "SELL" means a buyer took it.
            passive = orders.get(h["order_id"], {})
            fills.append(
                {
                    "step": step_of(h["time"]),
                    "qty": h["quantity"],
                    "price": h["price"] if h["price"] is not None else passive.get("price"),
                    "sign": 1 if h["side"] == "SELL" else -1,
                    "maker": h["agent_id"],
                    "maker_order": h["order_id"],
                    "taker": h["oppos_agent_id"],
                    "taker_order": h["oppos_order_id"],
                }
            )
        elif h["type"] in ("CANCEL", "CANCEL_PARTIAL"):
            cancels.append({"step": step_of(h["time"]), "order": h["order_id"], "type": h["type"]})

    mark = oracle.observe_price(SYMBOL, close, sigma_n=0, random_state=np.random.RandomState(0))
    pnl, holdings = {}, {"cash": 0, "shares": 0}
    for a in agents[1:]:
        cash = a.holdings.get("CASH", 0) - a.starting_cash
        shares = a.holdings.get(SYMBOL, 0)
        holdings["cash"] += cash
        holdings["shares"] += shares
        pnl.setdefault(kind[a.id], 0.0)
        pnl[kind[a.id]] += (cash + shares * mark) / 100.0  # dollars
    return {
        "seed": seed,
        "step_seconds": step_ns / 1e9,
        "bids": bids,
        "asks": asks,
        "fundamental": fundamental,
        "orders": orders,
        "fills": fills,
        "cancels": cancels,
        "kind": kind,
        "net_cash": holdings["cash"],
        "net_shares": holdings["shares"],
        "close_fundamental": mark,
        "background_pnl": pnl,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sessions", type=int, default=200)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    seeds = list(range(args.seed, args.seed + args.sessions))
    with Pool(args.jobs) as pool:
        for record in pool.imap(session, seeds):
            (args.out / f"session_{record['seed']}.json").write_text(json.dumps(record, default=int))
            print(record["seed"], len(record["fills"]), "fills")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
