"""Run MarketClash's reference strategies inside ABIDES's RMSC04 market (checks A2-A4).

Runs under ABIDES's own environment (README.md). Each session is RMSC04's default with one more agent:
one of the strategies of tools/zoo.py, trading alone against the background as in validate_market.py.
The agent wakes once per MarketClash step (1.8 s of the 30-minute session). It queries the top five
levels and the net taker volume of the last step, builds the arena's observation from them, and
applies the actions with the arena's limits (50 shares of position, 10 per order). Immediate-or-cancel
orders, used by the oracle, are emulated by cancelling what remains of them at the next wake-up.
Positions are marked at the fundamental at the close, as in MarketClash.

Adding an agent changes the latency model, so these sessions are not paired with the background-only
ones (run_rmsc04.py).

    third_party/abides-env/bin/python -I run_rmsc04_strategies.py --sessions 200 --out logs/abides/strategies
"""

import argparse
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from abides_core import abides
from abides_markets.agents import TradingAgent
from abides_markets.configs import rmsc04
from abides_markets.messages.query import QuerySpreadResponseMsg, QueryTransactedVolResponseMsg
from abides_markets.orders import Side
from abides_markets.utils import generate_latency_model

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import zoo  # noqa: E402

N_STEPS = 1000
SYMBOL = "ABM"
SEED = 20_000_000
LIMITS = {"max_position": 50, "max_order_qty": 10, "max_orders_per_step": 10, "max_open_orders": 20}
STRATEGIES = [
    *(n for n in zoo.ZOO if n != "noop"),
    zoo.ORACLE,
    *zoo.ROUND_TRIPS,
]


class ZooAgent(TradingAgent):
    """One of MarketClash's reference strategies, woken once per MarketClash step."""

    def __init__(self, id, name, strategy: str, seed: int, starting_cash: int):
        super().__init__(
            id, name, "ZooAgent", np.random.RandomState(seed=seed % 2**32), starting_cash, log_orders=False
        )
        self.strategy, self.seed = strategy, seed
        self.on_step = None
        self.pending = set()
        self.ioc_orders = []
        self.rejected = 0

    def kernel_starting(self, start_time):
        super().kernel_starting(start_time)
        self.oracle = self.kernel.oracle
        if self.strategy == zoo.ORACLE:
            self.on_step = zoo.oracle(
                lambda: self.oracle.observe_price(SYMBOL, self.current_time, self.random_state, sigma_n=0)
            )
        elif self.strategy in zoo.ROUND_TRIPS:
            qty, leg = zoo.ROUND_TRIPS[self.strategy]
            self.on_step = zoo.round_trip(qty, leg, zoo.BUY if self.seed % 2 == 0 else zoo.SELL)
        else:
            self.on_step = zoo.ZOO[self.strategy]()

    def step_ns(self):
        return (self.mkt_close - self.mkt_open) / N_STEPS

    def get_wake_frequency(self):
        return int(self.step_ns())

    def wakeup(self, current_time):
        if not super().wakeup(current_time):
            return
        for order_id in self.ioc_orders:
            if order_id in self.orders:
                self.cancel_order(self.orders[order_id])
        self.ioc_orders = []
        self.pending = {"spread", "volume"}
        self.get_current_spread(SYMBOL, depth=5)
        self.get_transacted_volume(SYMBOL, lookback_period=f"{int(self.step_ns())}ns")

    def receive_message(self, current_time, sender_id, message):
        super().receive_message(current_time, sender_id, message)
        if isinstance(message, QuerySpreadResponseMsg):
            self.pending.discard("spread")
        elif isinstance(message, QueryTransactedVolResponseMsg):
            self.pending.discard("volume")
        else:
            return
        if self.pending or self.mkt_closed:
            return
        step = int((current_time - self.mkt_open) // self.step_ns())
        if step < N_STEPS:
            self.act(step)
            self.set_wakeup(int(self.mkt_open + (step + 1) * self.step_ns()))

    def act(self, step):
        bids, asks = self.known_bids.get(SYMBOL, []), self.known_asks.get(SYMBOL, [])
        buy_volume, sell_volume = self.transacted_volume.get(SYMBOL, (0, 0))
        position = self.holdings.get(SYMBOL, 0)
        obs = {
            "step": step,
            "n_steps": N_STEPS,
            "best_bid": bids[0][0] if bids else None,
            "best_ask": asks[0][0] if asks else None,
            "bids": [list(level) for level in bids[:5]],
            "asks": [list(level) for level in asks[:5]],
            "trades": [[None, buy_volume, zoo.BUY], [None, sell_volume, zoo.SELL]],
            "position": position,
            "limits": dict(LIMITS),
        }
        for action in (self.on_step(obs) or [])[: LIMITS["max_orders_per_step"]]:
            self.apply(action, position)

    def apply(self, action, position):
        if action.get("type") == "cancel_all":
            self.cancel_all_orders()
            return
        qty, side = int(action["qty"]), action["side"]
        resting = [o for o in self.orders.values() if (o.side.is_bid()) == (side == zoo.BUY)]
        pending = sum(o.quantity for o in resting)
        signed = qty if side == zoo.BUY else -qty
        if (
            qty <= 0
            or qty > LIMITS["max_order_qty"]
            or abs(position + signed + (pending if side == zoo.BUY else -pending)) > LIMITS["max_position"]
        ):
            self.rejected += 1
            return
        abides_side = Side.BID if side == zoo.BUY else Side.ASK
        if action["type"] == "market":
            self.place_market_order(SYMBOL, qty, abides_side)
        else:
            if len(self.orders) >= LIMITS["max_open_orders"]:
                self.rejected += 1
                return
            before = set(self.orders)
            self.place_limit_order(SYMBOL, qty, abides_side, int(action["price"]))
            if action.get("ioc"):
                self.ioc_orders += list(set(self.orders) - before)


def session(args):
    seed, strategy = args
    config = rmsc04.build_config(seed=seed, stdout_log_level="WARNING")
    agents = config["agents"]
    agents.append(ZooAgent(len(agents), "zoo", strategy, seed, starting_cash=10_000_000))
    config["agent_latency_model"] = generate_latency_model(len(agents))
    end_state = abides.run(config)
    bot = end_state["agents"][-1]
    oracle = config["custom_properties"]["oracle"]
    mark = oracle.observe_price(SYMBOL, bot.mkt_close, np.random.RandomState(0), sigma_n=0)
    shares = bot.holdings.get(SYMBOL, 0)
    cash = bot.holdings["CASH"] - bot.starting_cash
    return {
        "seed": seed,
        "strategy": strategy,
        "pnl": round((cash + shares * mark) / 100.0, 2),
        "final_position": shares,
        "rejected": bot.rejected,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sessions", type=int, default=200)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--strategies", default=None, help="Semicolon-separated subset of the strategy names")
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    names = args.strategies.split(";") if args.strategies else STRATEGIES
    tasks = [(s, n) for n in names for s in range(args.seed, args.seed + args.sessions)]
    args.out.mkdir(parents=True, exist_ok=True)
    results = []
    with Pool(args.jobs) as pool:
        for record in pool.imap_unordered(session, tasks):
            results.append(record)
    (args.out / "strategies.json").write_text(json.dumps(sorted(results, key=lambda r: (r["strategy"], r["seed"]))))
    for name in names:
        pnl = [r["pnl"] for r in results if r["strategy"] == name]
        print(f"{name}: mean {np.mean(pnl):+.2f}, sd {np.std(pnl):.2f}, n {len(pnl)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
