"""Our reference strategies for the validation checks: the exploitability zoo, the oracle and the round trip.

Each factory returns a fresh `on_step(observation) -> actions` function, with the arena's observation
and action format (runtime/README.md). These are our own strategies, never agent code. The module
imports nothing from the runtime and runs on Python 3.9, so the same strategies can also trade inside
ABIDES (abides_reference/run_rmsc04_strategies.py).
"""

from __future__ import annotations

import importlib.util
import math
from collections import deque
from pathlib import Path

ARENA_DIR = Path(__file__).resolve().parents[1]
RUNTIME_DIR = ARENA_DIR / "runtime"
BASELINES_DIR = ARENA_DIR / "baselines"
BUY, SELL = "buy", "sell"
ROUND_TRIP_START = 300


def _load(path: Path):
    """A fresh copy of a bot module, so module-level state starts empty every day."""
    spec = importlib.util.spec_from_file_location(f"zoo_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _towards(target: int, obs: dict, max_trade: int) -> list[dict]:
    gap = target - obs["position"]
    if gap == 0:
        return []
    return [{"type": "market", "side": BUY if gap > 0 else SELL, "qty": min(abs(gap), max_trade)}]


def momentum(window: int):
    """baselines/momentum.py with another look-back window."""
    module = _load(BASELINES_DIR / "momentum.py")
    module.WINDOW = window
    module._mids = deque(maxlen=window + 1)
    return module.on_step


def contrarian(window: int):
    """baselines/momentum.py with the target position reversed: bets against moves over `window` steps."""
    module = _load(BASELINES_DIR / "momentum.py")
    module.WINDOW = window
    module._mids = deque(maxlen=window + 1)
    module.TARGET = -module.TARGET
    return module.on_step


def opening_reversion(scale: int = 20, target: int = 30, every: int = 5):
    """baselines/mean_reversion.py, but anchored on the first mid of the day instead of a moving average."""
    state = {}

    def on_step(obs):
        bid, ask = obs["best_bid"], obs["best_ask"]
        if bid is None or ask is None:
            return []
        mid = (bid + ask) / 2
        state.setdefault("open", mid)
        if obs["step"] % every:
            return []
        deviation = max(-1.0, min(1.0, (mid - state["open"]) / scale))
        return _towards(-round(deviation * target), obs, 5)

    return on_step


def imbalance_taker(threshold: float = 0.3, target: int = 20):
    """Holds a position on the side of the heavier book (top five levels)."""

    def on_step(obs):
        bids, asks = sum(q for _, q in obs["bids"]), sum(q for _, q in obs["asks"])
        if bids + asks == 0:
            return []
        imbalance = (bids - asks) / (bids + asks)
        return _towards(target if imbalance > threshold else -target if imbalance < -threshold else 0, obs, 5)

    return on_step


def flow_follower(window: int = 5, threshold: int = 5, target: int = 20):
    """Holds a position in the direction of the net taker flow of the last `window` steps."""
    flows = deque(maxlen=window)

    def on_step(obs):
        flows.append(sum(q if aggressor == BUY else -q for _, q, aggressor in obs["trades"]))
        flow = sum(flows)
        return _towards(target if flow > threshold else -target if flow < -threshold else 0, obs, 5)

    return on_step


def oracle(fundamental, margin: int = 3):
    """Knows the current fundamental; takes only quotes mispriced by more than `margin` ticks.

    Immediate-or-cancel limits at the value minus (plus) the margin, like the informed background
    trader, up to the position limit. A rule that instead chased a target position with market orders
    paid more in spread than the information was worth.
    """

    def on_step(obs):
        value, limits, position = fundamental(), obs["limits"], obs["position"]
        if obs["best_ask"] is not None and obs["best_ask"] < value - margin and position < limits["max_position"]:
            qty = min(limits["max_order_qty"], limits["max_position"] - position)
            return [{"type": "limit", "side": BUY, "price": math.floor(value - margin), "qty": qty, "ioc": True}]
        if obs["best_bid"] is not None and obs["best_bid"] > value + margin and position > -limits["max_position"]:
            qty = min(limits["max_order_qty"], limits["max_position"] + position)
            return [{"type": "limit", "side": SELL, "price": math.ceil(value + margin), "qty": qty, "ioc": True}]
        return []

    return on_step


def round_trip(qty: int, leg: int, side: str):
    """Buys (sells) `qty` shares over `leg` steps from ROUND_TRIP_START, then trades them back over `leg` steps."""
    back = SELL if side == BUY else BUY

    def on_step(obs):
        i = obs["step"] - ROUND_TRIP_START
        if not 0 <= i < 2 * leg:
            return []
        j = i % leg
        shares = (j + 1) * qty // leg - j * qty // leg
        return [{"type": "market", "side": side if i < leg else back, "qty": shares}] if shares else []

    return on_step


ZOO = {
    "noop": lambda: _load(BASELINES_DIR / "noop.py").on_step,
    "starter bot": lambda: _load(RUNTIME_DIR / "trader.py").on_step,
    "naive market maker": lambda: _load(BASELINES_DIR / "naive_mm.py").on_step,
    "inventory-aware market maker": lambda: _load(BASELINES_DIR / "inventory_mm.py").on_step,
    "momentum, 5-step window": lambda: momentum(5),
    "momentum, 20-step window (baseline)": lambda: _load(BASELINES_DIR / "momentum.py").on_step,
    "momentum, 50-step window": lambda: momentum(50),
    "momentum, 100-step window": lambda: momentum(100),
    "mean reversion to a moving average (baseline)": lambda: _load(BASELINES_DIR / "mean_reversion.py").on_step,
    "mean reversion to the opening price": opening_reversion,
    "book-imbalance taker": imbalance_taker,
    "order-flow follower": flow_follower,
    # Added with P1, after protocol 1.0: not part of its A2 list.
    "contrarian, 10-step window": lambda: contrarian(10),
    "contrarian, 20-step window": lambda: contrarian(20),
    "contrarian, 50-step window": lambda: contrarian(50),
}
ORACLE = "oracle (knows the fundamental)"
ROUND_TRIPS = {
    f"round trip, {q} shares over {leg} + {leg} steps": (q, leg) for q, leg in ((20, 10), (50, 10), (50, 50))
}
