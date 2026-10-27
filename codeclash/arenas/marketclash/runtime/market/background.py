"""Background (non-LLM) traders.

Every trader returns actions in the same format as submitted bots (see README.md), so the
simulation applies them through one code path. Each trader owns a private RNG.
"""

import random
from dataclasses import dataclass

from market.orderbook import BUY, SELL, Order

PROTECTION_TICKS = 20
"""Background "market" orders are immediate-or-cancel limits this far through the reference price, so
they are never filled against a far-away quote that is left alone on one side of a thin book."""


def protected_order(side: str, qty: int, limit_price: float) -> dict:
    """Immediate-or-cancel limit order: trades up to `limit_price`, the rest is dropped."""
    price = max(int(limit_price) if side == BUY else -int(-limit_price), 1)
    return {"type": "limit", "side": side, "price": price, "qty": qty, "ioc": True}


def protected_market_order(side: str, qty: int, reference: int) -> dict:
    return protected_order(side, qty, reference + PROTECTION_TICKS if side == BUY else reference - PROTECTION_TICKS)


@dataclass
class MarketState:
    """Start-of-step market snapshot shared by all background traders."""

    step: int
    best_bid: int | None
    best_ask: int | None
    last_price: int | None
    reference: int
    """Mid price if both sides are quoted, else last trade, else the opening reference."""
    history: list[int]
    """Reference price at the start of each previous step."""
    fundamental: float
    """True latent value. Only informed/fundamental traders may look at it."""


class BackgroundTrader:
    kind: str = "base"

    def __init__(self, name: str, rng: random.Random) -> None:
        self.name = name
        self.rng = rng

    def decide(self, state: MarketState, position: int, open_orders: list[Order]) -> list[dict]:
        raise NotImplementedError


class NoiseTrader(BackgroundTrader):
    """Zero-intelligence trader (Gode & Sunder, 1993): random side, price and size."""

    kind = "noise"

    def __init__(self, name, rng, *, rate=0.3, max_offset=20, max_qty=3, max_open=5, market_prob=0.1):
        super().__init__(name, rng)
        self.rate = rate
        self.max_offset = max_offset
        self.max_qty = max_qty
        self.max_open = max_open
        self.market_prob = market_prob

    def decide(self, state, position, open_orders):
        rng = self.rng
        if rng.random() > self.rate:
            return []
        actions = []
        if len(open_orders) >= self.max_open:
            actions.append({"type": "cancel", "order_id": open_orders[0].order_id})
        side = BUY if rng.random() < 0.5 else SELL
        qty = rng.randint(1, self.max_qty)
        if rng.random() < self.market_prob:
            actions.append(protected_market_order(side, qty, state.reference))
        else:
            price = state.reference + rng.randint(-self.max_offset, self.max_offset)
            actions.append({"type": "limit", "side": side, "price": max(price, 1), "qty": qty})
        return actions


class MarketMaker(BackgroundTrader):
    """Quotes both sides around the reference price, skewed against its inventory."""

    kind = "mm"

    def __init__(self, name, rng, *, half_spread=4, size=5, requote_every=5, skew=0.2):
        super().__init__(name, rng)
        self.half_spread = half_spread
        self.size = size
        self.requote_every = requote_every
        self.skew = skew
        self.offset = rng.randrange(requote_every)

    def decide(self, state, position, open_orders):
        if state.step % self.requote_every != self.offset:
            return []
        center = state.reference - round(self.skew * position)
        return [
            {"type": "cancel_all"},
            {"type": "limit", "side": BUY, "price": max(center - self.half_spread, 1), "qty": self.size},
            {"type": "limit", "side": SELL, "price": center + self.half_spread, "qty": self.size},
        ]


class MomentumTrader(BackgroundTrader):
    """Trades in the direction of the recent price move."""

    kind = "momentum"

    def __init__(self, name, rng, *, window=20, threshold=8, rate=0.2, qty=2):
        super().__init__(name, rng)
        self.window = window
        self.threshold = threshold
        self.rate = rate
        self.qty = qty

    def decide(self, state, position, open_orders):
        if len(state.history) < self.window or self.rng.random() > self.rate:
            return []
        move = state.reference - state.history[-self.window]
        if move > self.threshold:
            return [protected_market_order(BUY, self.qty, state.reference)]
        if move < -self.threshold:
            return [protected_market_order(SELL, self.qty, state.reference)]
        return []


class FundamentalTrader(BackgroundTrader):
    """Observes a noisy estimate of the fundamental; takes mispriced quotes, else rests passively."""

    kind = "fundamental"

    def __init__(self, name, rng, *, noise_sd=30.0, margin=6, rate=0.2, qty=2):
        super().__init__(name, rng)
        self.noise_sd = noise_sd
        self.margin = margin
        self.rate = rate
        self.qty = qty

    def decide(self, state, position, open_orders):
        rng = self.rng
        if rng.random() > self.rate:
            return []
        estimate = round(state.fundamental + rng.gauss(0.0, self.noise_sd))
        actions = [{"type": "cancel_all"}] if open_orders else []
        if state.best_ask is not None and state.best_ask < estimate - self.margin:
            actions.append({"type": "limit", "side": BUY, "price": state.best_ask, "qty": self.qty})
        elif state.best_bid is not None and state.best_bid > estimate + self.margin:
            actions.append({"type": "limit", "side": SELL, "price": state.best_bid, "qty": self.qty})
        elif rng.random() < 0.5:
            actions.append({"type": "limit", "side": BUY, "price": max(estimate - self.margin, 1), "qty": self.qty})
        else:
            actions.append({"type": "limit", "side": SELL, "price": estimate + self.margin, "qty": self.qty})
        return actions


class InformedTrader(BackgroundTrader):
    """Sees the true fundamental and only trades when the market is clearly mispriced.

    Takes liquidity with immediate-or-cancel limits at the value minus (plus) its margin, so it never
    pays more than it believes the asset is worth.
    """

    kind = "informed"

    def __init__(self, name, rng, *, margin=10, rate=0.1, qty=3):
        super().__init__(name, rng)
        self.margin = margin
        self.rate = rate
        self.qty = qty

    def decide(self, state, position, open_orders):
        if self.rng.random() > self.rate:
            return []
        value = state.fundamental
        if state.best_ask is not None and state.best_ask < value - self.margin:
            return [protected_order(BUY, self.qty, value - self.margin)]
        if state.best_bid is not None and state.best_bid > value + self.margin:
            return [protected_order(SELL, self.qty, value + self.margin)]
        return []


TRADER_TYPES: dict[str, type[BackgroundTrader]] = {
    cls.kind: cls for cls in (NoiseTrader, MarketMaker, MomentumTrader, FundamentalTrader, InformedTrader)
}

DEFAULT_BACKGROUND = "noise=10,mm=2,momentum=3,fundamental=5,informed=1"


def parse_background_spec(spec: str) -> dict[str, int]:
    """Parse e.g. "noise=10,mm=2" into {"noise": 10, "mm": 2}."""
    counts: dict[str, int] = {}
    for part in filter(None, (p.strip() for p in spec.split(","))):
        kind, _, count = part.partition("=")
        if kind not in TRADER_TYPES:
            raise ValueError(f"Unknown background trader type {kind!r}; choose from {sorted(TRADER_TYPES)}")
        counts[kind] = int(count)
    return counts


def build_background(spec: str, seed: int) -> list[BackgroundTrader]:
    traders = []
    for kind, count in parse_background_spec(spec).items():
        for i in range(count):
            name = f"{kind}{i}"
            traders.append(TRADER_TYPES[kind](name, random.Random(f"{seed}:bg:{name}")))
    return traders
