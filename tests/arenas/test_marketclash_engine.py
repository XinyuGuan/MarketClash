"""Tests for the MarketClash runtime (order book, trading day, bot sandbox, runner).

The runtime is the arena's /workspace and is not part of the codeclash package, so it is
imported from its directory. Runner tests spawn real bot processes but need no Docker.
"""

import json
import sys
from pathlib import Path

RUNTIME_DIR = Path(__file__).resolve().parents[2] / "codeclash" / "arenas" / "marketclash" / "runtime"
sys.path.insert(0, str(RUNTIME_DIR))

import run_market  # noqa: E402
from market.orderbook import BUY, SELL, OrderBook  # noqa: E402
from market.simulation import TradingDay  # noqa: E402


class TestOrderBook:
    def test_price_time_priority(self):
        book = OrderBook()
        book.submit("a", SELL, 2, 101)
        book.submit("b", SELL, 2, 101)
        book.submit("c", SELL, 2, 100)

        _, resting, fills = book.submit("taker", BUY, 5, None)

        assert resting is None
        assert [(f.seller, f.price, f.qty) for f in fills] == [("c", 100, 2), ("a", 101, 2), ("b", 101, 1)]
        assert book.depth(SELL) == [[101, 1]]

    def test_fills_at_maker_price_and_rests_remainder(self):
        book = OrderBook()
        book.submit("maker", SELL, 1, 101)

        order_id, resting, fills = book.submit("taker", BUY, 3, 105)

        assert [(f.price, f.qty, f.aggressor) for f in fills] == [(101, 1, BUY)]
        assert resting is not None and resting.qty == 2 and resting.price == 105
        assert book.best_bid() == 105 and book.best_ask() is None
        assert book.open_orders("taker")[0].order_id == order_id

    def test_market_order_drops_unfilled_quantity(self):
        book = OrderBook()
        book.submit("maker", BUY, 1, 99)

        _, resting, fills = book.submit("taker", SELL, 4, None)

        assert resting is None
        assert sum(f.qty for f in fills) == 1
        assert book.best_bid() is None and book.best_ask() is None

    def test_self_trade_prevention_cancels_incoming(self):
        book = OrderBook()
        book.submit("a", SELL, 2, 100)

        _, resting, fills = book.submit("a", BUY, 2, 100)

        assert resting is None and fills == []
        assert book.stp_intercepts == {"a": 1}
        assert book.depth(SELL) == [[100, 2]]

    def test_cancel_requires_owner(self):
        book = OrderBook()
        order_id, _, _ = book.submit("a", BUY, 1, 99)

        assert book.cancel("b", order_id) is False
        assert book.cancel("a", order_id) is True
        assert book.best_bid() is None


class FakeController:
    """In-process stand-in for PolicyController that replays a fixed policy."""

    timeout = 0.05
    disabled = False

    def __init__(self, policy):
        self.policy = policy
        self._obs = None

    def send(self, observation, step):
        self._obs = observation

    def receive(self, deadline, step):
        return self.policy(self._obs)

    def stats(self):
        return {"decisions": 0, "timeouts": 0, "skipped_steps": 0, "errors": 0, "disabled": False, "error_samples": []}


class TestTradingDay:
    def test_same_seed_same_day(self):
        first = TradingDay({}, seed=3, n_steps=200).run()
        second = TradingDay({}, seed=3, n_steps=200).run()
        other = TradingDay({}, seed=4, n_steps=200).run()

        assert first == second
        assert first["trades"] and first["trades"] != other["trades"]

    def test_trading_is_zero_sum(self):
        day = TradingDay(
            {"bot": FakeController(lambda obs: [{"type": "market", "side": BUY, "qty": 1}])}, seed=1, n_steps=100
        )
        day.run()

        assert sum(a.position for a in day.accounts.values()) == 0
        assert sum(a.cash for a in day.accounts.values()) == 0

    def test_bot_limits_are_enforced(self):
        def policy(obs):
            return [{"type": "market", "side": BUY, "qty": 10}, {"type": "limit", "side": BUY, "price": 1.5, "qty": 1}]

        day = TradingDay({"bot": FakeController(policy)}, seed=1, n_steps=100)
        result = day.run()["bots"]["bot"]

        assert abs(day.accounts["bot"].position) <= day.limits["max_position"]
        assert result["rejected"] > 0
        assert any("price must be a positive integer" in s for s in result["reject_samples"])

    def test_fundamental_hidden_unless_revealed(self):
        hidden = TradingDay({}, seed=1, n_steps=20).run()
        revealed = TradingDay({}, seed=1, n_steps=20, reveal_fundamental=True).run()

        assert "fundamental" not in hidden
        assert len(revealed["fundamental"]) == 20


BOTS = {
    "good": (RUNTIME_DIR / "trader.py").read_text(),
    "crasher": "def on_step(obs):\n    raise ValueError('boom')\n",
    "sleeper": "import time\n\ndef on_step(obs):\n    time.sleep(0.2)\n    return []\n",
    "noimport": "import nonexistent_module_xyz\n",
}


def write_bots(tmp_path: Path, names: list[str]) -> list[str]:
    args = []
    for name in names:
        path = tmp_path / "bots" / name / "trader.py"
        path.parent.mkdir(parents=True)
        path.write_text(BOTS[name])
        args.append(f"--agent={name}={path}")
    return args


class TestRunner:
    def test_misbehaving_bots_are_contained(self, tmp_path):
        output = tmp_path / "out" / "market_results.json"
        agents = write_bots(tmp_path, ["good", "crasher", "sleeper", "noimport"])

        assert run_market.main([*agents, "--sims=1", "--steps=60", f"--output={output}"]) == 0

        players = json.loads(output.read_text())["players"]
        assert players["good"]["decisions"] == 60 and players["good"]["errors"] == 0
        assert players["crasher"]["days_disabled"] == 1
        assert "ValueError: boom" in players["crasher"]["error_samples"][0]
        assert players["sleeper"]["timeouts"] >= 1
        assert players["noimport"]["days_disabled"] == 1
        assert "startup error" in players["noimport"]["error_samples"][0]
        assert (tmp_path / "out" / "days" / "day_0.json").exists()

    def test_agent_order_does_not_change_results(self, tmp_path):
        good = BOTS["good"]
        for name in ("a", "b"):
            (tmp_path / name).mkdir()
            (tmp_path / name / "trader.py").write_text(good)
        a, b = f"--agent=a={tmp_path / 'a' / 'trader.py'}", f"--agent=b={tmp_path / 'b' / 'trader.py'}"

        run_market.main([a, b, "--sims=1", "--steps=100", f"--output={tmp_path / 'r1' / 'r.json'}"])
        run_market.main([b, a, "--sims=1", "--steps=100", f"--output={tmp_path / 'r2' / 'r.json'}"])

        day1 = (tmp_path / "r1" / "days" / "day_0.json").read_text()
        day2 = (tmp_path / "r2" / "days" / "day_0.json").read_text()
        assert day1 == day2
