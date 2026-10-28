"""Step-0 diagnostics of the background market: measurements only, the market model is not changed.

The v1 market fails "no autocorrelation of returns" (10-step mid returns: 0.36, 0.31, 0.20 at lags 1-3)
while it passes "long memory of order signs" (results/market-facts-v1.md). Before any background trader
is changed, each section below tests candidate explanations from the literature review in
doc/validation-review.md. All runs use development seeds (from DEV_SEED), which the calibration
(3,000,000) and validation (4,000,000) runs never use. Autocorrelations use the definitions of
market_facts.py (pooled over days, pairs within a day).

- signs: who produces the order-sign memory. The trade-sign autocorrelation is split into pairs of
  trades by the same trader (order splitting), by different traders of the same type (herding) and by
  traders of different types (Toth et al. 2015), per fill and per taker order.
- discovery: how fast the price absorbs news. The mid's response to fundamental jumps, the half-life
  of the gap between mid and fundamental, return autocorrelation after jumps and in quiet periods, and
  the autocorrelation of the fundamental's own returns.
- horizons: lag-1 autocorrelation of q-step mid returns for q = 1..100, in the default market and with
  one background setting changed at a time. A setting that moves the trend horizon shapes it.
- impact: metaorders over a grid of sizes and durations, against the same day without them, at
  completion and after it.
- lifecycle: how resting orders leave the book (filled, cancelled, left at the close) per trader
  type, and how often one side of the book is empty or the reference price is frozen.
- zoo: simple strategies that use only public information, and an oracle that knows the fundamental,
  each alone in the market with the arena's limits. These are our own strategies, run in-process.

    python codeclash/arenas/marketclash/tools/diagnose_market.py --out logs/diagnostics/v1
"""

import argparse
import importlib.util
import json
import math
import sys
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
sys.path.insert(0, str(TOOLS_DIR.parent / "runtime"))

from evaluate import BASELINES_DIR, RUNTIME_DIR, estimate  # noqa: E402
from market.background import DEFAULT_BACKGROUND  # noqa: E402
from market.orderbook import BUY, SELL, OrderBook  # noqa: E402
from market.simulation import TradingDay  # noqa: E402
from market_facts import _acf, _mids  # noqa: E402

DEV_SEED = 5_000_000
N_STEPS = 1000
BAR = 10
LAGS = (1, 2, 3)
SIGN_LAGS = (1, 2, 5, 10, 20, 50, 100)
DECAY_LAGS = (10, 20, 50, 100, 200, 500, 1000)
BAR_SIZES = (1, 2, 5, 10, 20, 50, 100)
MIN_JUMP = 30  # ticks
JUMP_WINDOW = 200  # steps
ABSORPTION = (0, 5, 10, 20, 50, 100, 200)
GAP_LAGS = 400
IMPACT_START = 300
IMPACT_SIZES = (4, 8, 16, 32, 64, 128)
IMPACT_DURATIONS = (25, 50, 100, 200)
RELAXATION = (100, 300)
IMPACT_LIMITS = {"max_position": 10_000, "max_order_qty": 1_000}
"""The probe is ours; the arena's limits (50 shares) would cap the larger metaorders."""

WITHOUT = {
    kind: ",".join(p for p in DEFAULT_BACKGROUND.split(",") if not p.startswith(kind))
    for kind in ("momentum", "fundamental")
}
VARIANTS = {
    "default": (None, None),
    "momentum window 10 (default 20)": (None, {"traders": {"momentum": {"window": 10}}}),
    "momentum window 40": (None, {"traders": {"momentum": {"window": 40}}}),
    "no momentum traders": (WITHOUT["momentum"], None),
    "no fundamental traders": (WITHOUT["fundamental"], None),
    "market makers requote every step (default 5)": (None, {"traders": {"mm": {"requote_every": 1}}}),
    "market makers requote every 10 steps": (None, {"traders": {"mm": {"requote_every": 10}}}),
    "fundamental reverts twice as fast (kappa 0.01)": (None, {"fundamental": {"kappa": 0.01}}),
    "fundamental reverts half as fast (kappa 0.0025)": (None, {"fundamental": {"kappa": 0.0025}}),
    "no fundamental jumps": (None, {"fundamental": {"jump_prob": 0.0}}),
}


# --- Instrumented simulation ---


class TrackingBook(OrderBook):
    """Order book that records how every resting order leaves it."""

    def __init__(self) -> None:
        super().__init__()
        self.step = 0
        self.placed: dict[int, tuple[str, int]] = {}
        self.exits: list[tuple[str, str, int]] = []
        """(owner, "fill" or "cancel", lifetime in steps)."""
        self.incoming: list[tuple[str, bool, bool]] = []
        """(owner, resting limit order, traded on arrival)."""
        self._reason = "fill"

    def submit(self, owner, side, qty, price=None, *, ioc=False):
        order_id, resting, fills = super().submit(owner, side, qty, price, ioc=ioc)
        self.incoming.append((owner, price is not None and not ioc, bool(fills)))
        if resting is not None:
            self.placed[order_id] = (owner, self.step)
        return order_id, resting, fills

    def cancel(self, owner, order_id):
        self._reason = "cancel"
        try:
            return super().cancel(owner, order_id)
        finally:
            self._reason = "fill"

    def cancel_all(self, owner):
        self._reason = "cancel"
        try:
            return super().cancel_all(owner)
        finally:
            self._reason = "fill"

    def _remove(self, order):
        super()._remove(order)
        owner, placed = self.placed.pop(order.order_id)
        self.exits.append((owner, self._reason, self.step - placed))


class InstrumentedDay(TradingDay):
    """Records the taker of every fill, the fundamental's jumps and the order lifecycle."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.book = TrackingBook()
        self.takers: list[tuple[int, str, int]] = []
        """Per fill: (sign, taker, taker order id)."""
        self.jumps: list[tuple[int, float]] = []
        fundamental, advance = self.fundamental, self.fundamental.step

        def step(activity: float = 1.0) -> float:
            # Called once at the start of every step, after self.step is set.
            self.book.step = self.step
            jumps, before = fundamental.n_jumps, fundamental.value
            value = advance(activity)
            if fundamental.n_jumps > jumps:
                self.jumps.append((self.step, value - before))
            return value

        fundamental.step = step

    def _settle(self, fill) -> None:
        super()._settle(fill)
        taker = fill.buyer if fill.aggressor == BUY else fill.seller
        self.takers.append((1 if fill.aggressor == BUY else -1, taker, fill.taker_order_id))


def simulate_day(seed: int, background: str | None, params: dict | None) -> dict:
    day = InstrumentedDay(
        {},
        seed=seed,
        n_steps=N_STEPS,
        background_spec=background or DEFAULT_BACKGROUND,
        reveal_fundamental=True,
        market_params=params,
    )
    return day_record(day, day.run())


def day_record(day: InstrumentedDay, log: dict) -> dict:
    kinds = {t.name: t.kind for t in day.background}
    book = day.book
    exits = [(kinds[owner], reason, life) for owner, reason, life in book.exits]
    exits += [(kinds[owner], "close", N_STEPS - placed) for owner, placed in book.placed.values()]
    quoted = [(b, a) for b, a, _ in log["prices"]]
    return {
        "mids": _mids(log["prices"]),
        "fundamental": log["fundamental"],
        "jumps": day.jumps,
        "signs": [s for s, _, _ in day.takers],
        "takers": [t for _, t, _ in day.takers],
        "kinds": [kinds[t] for _, t, _ in day.takers],
        "taker_orders": [i for _, _, i in day.takers],
        "exits": exits,
        "incoming": [(kinds[owner], limit, traded) for owner, limit, traded in book.incoming],
        "empty_side": sum(b is None or a is None for b, a in quoted) / N_STEPS,
        "wide_spread": sum(b is not None and a is not None and a - b > 30 for b, a in quoted) / N_STEPS,
    }


# --- Signs ---


def acf_at(rows: list[np.ndarray], lags) -> list[float]:
    """Pooled autocorrelation at the given lags, pairs within a day only (as market_facts._acf)."""
    flat = np.concatenate(rows)
    mean, var = flat.mean(), flat.var()
    out = []
    for k in lags:
        num = sum(((r[:-k] - mean) * (r[k:] - mean)).sum() for r in rows if len(r) > k)
        den = sum(len(r) - k for r in rows if len(r) > k)
        out.append(float(num / den / var))
    return out


def _order_signs(day: dict) -> np.ndarray:
    """Trade signs counting each incoming order once (its fills are consecutive)."""
    signs, ids = np.array(day["signs"], float), np.array(day["taker_orders"])
    return signs[np.r_[True, ids[1:] != ids[:-1]]] if ids.size else signs


def sign_decay(days: list[dict], resamples: int = 200) -> dict:
    """Order-sign autocorrelation per taker order at DECAY_LAGS, and its fitted power-law exponent.

    Splitting parent orders with a size tail exponent alpha predicts an exponent of alpha - 1 (Lillo, Mike &
    Farmer 2005). The interval resamples whole days.
    """

    def exponent(acf):
        lags, values = np.array(DECAY_LAGS, float), np.array(acf)
        ok = values > 0
        return float(-np.polyfit(np.log(lags[ok]), np.log(values[ok]), 1)[0]) if ok.sum() >= 3 else math.nan

    rows = [_order_signs(d) for d in days]
    acf = acf_at(rows, DECAY_LAGS)
    rng = np.random.default_rng(0)
    boot = [
        exponent(acf_at([rows[i] for i in rng.integers(0, len(rows), len(rows))], DECAY_LAGS)) for _ in range(resamples)
    ]
    return {
        "acf": {lag: round(v, 4) for lag, v in zip(DECAY_LAGS, acf, strict=True)},
        "exponent": round(exponent(acf), 3),
        "exponent_95": [round(float(np.nanquantile(boot, q)), 3) for q in (0.025, 0.975)],
    }


def sign_decomposition(days: list[dict], *, per_order: bool) -> dict:
    """Trade-sign autocorrelation split by who traded the two trades of each pair; the parts sum to the total."""
    seqs = []
    for d in days:
        signs, takers, kinds = np.array(d["signs"], float), np.array(d["takers"]), np.array(d["kinds"])
        if per_order:  # the fills of one incoming order are consecutive; keep the first
            ids = np.array(d["taker_orders"])
            first = np.r_[True, ids[1:] != ids[:-1]]
            signs, takers, kinds = signs[first], takers[first], kinds[first]
        seqs.append((signs, takers, kinds))
    flat = np.concatenate([s for s, _, _ in seqs])
    mean, var = flat.mean(), flat.var()
    all_kinds = sorted({k for _, _, ks in seqs for k in ks})
    out = {"trades": int(flat.size), "share": {}, "by_lag": {}}
    flat_kinds = np.concatenate([k for _, _, k in seqs])
    out["share"] = {k: round(float((flat_kinds == k).mean()), 3) for k in all_kinds}
    for lag in SIGN_LAGS:
        parts = {"same trader": 0.0, "same type, other trader": 0.0, "different types": 0.0}
        per_kind = {k: {"same trader": 0.0, "same type, other trader": 0.0} for k in all_kinds}
        pairs = 0
        for signs, takers, kinds in seqs:
            if len(signs) <= lag:
                continue
            product = (signs[:-lag] - mean) * (signs[lag:] - mean)
            same = takers[:-lag] == takers[lag:]
            same_kind = kinds[:-lag] == kinds[lag:]
            parts["same trader"] += product[same].sum()
            parts["same type, other trader"] += product[same_kind & ~same].sum()
            parts["different types"] += product[~same_kind].sum()
            for k in all_kinds:
                mask = kinds[:-lag] == k
                per_kind[k]["same trader"] += product[mask & same].sum()
                per_kind[k]["same type, other trader"] += product[mask & same_kind & ~same].sum()
            pairs += len(product)
        scale = pairs * var
        out["by_lag"][lag] = {
            "total": round(sum(parts.values()) / scale, 4),
            **{name: round(v / scale, 4) for name, v in parts.items()},
            "per_type": {k: {name: round(v / scale, 4) for name, v in p.items()} for k, p in per_kind.items()},
        }
    return out


# --- Discovery and horizons ---


def bar_returns(path: list[float], q: int) -> np.ndarray:
    return np.diff(np.log(np.asarray(path)[q - 1 :: q]))


def horizon_acf(days: list[dict], key: str) -> dict:
    return {q: round(float(_acf([bar_returns(d[key], q) for d in days], 1)[0]), 3) for q in BAR_SIZES}


def discovery(days: list[dict]) -> dict:
    # Mid and fundamental response to a jump, as a fraction of the jump.
    mid_response, value_response = {h: [] for h in ABSORPTION}, {h: [] for h in ABSORPTION}
    for d in days:
        mids, values = np.asarray(d["mids"]), np.asarray(d["fundamental"])
        for step, size in d["jumps"]:
            if abs(size) < MIN_JUMP or step < 1 or step + ABSORPTION[-1] >= N_STEPS:
                continue
            for h in ABSORPTION:
                mid_response[h].append((mids[step + h] - mids[step - 1]) / size)
                value_response[h].append((values[step + h] - values[step - 1]) / size)
    # Gap between mid and fundamental.
    gaps = [np.asarray(d["mids"]) - np.asarray(d["fundamental"]) for d in days]
    gap_acf = _acf(gaps, GAP_LAGS)
    below = np.nonzero(gap_acf < 0.5)[0]
    # Return autocorrelation after a jump and in quiet periods (no jump in the JUMP_WINDOW steps before).
    returns = [bar_returns(d["mids"], BAR) for d in days]
    flat = np.concatenate(returns)
    mean, var = flat.mean(), flat.var()
    conditional = {"after a jump": {}, "quiet": {}}
    for lag in LAGS:
        sums = {"after a jump": [0.0, 0], "quiet": [0.0, 0]}
        for d, r in zip(days, returns, strict=True):
            jumps = np.array([s for s, _ in d["jumps"]], dtype=int)
            ends = np.arange(len(r)) * BAR + 2 * BAR - 1  # step at which return j ends
            for j in range(len(r) - lag):
                recent_first = ((jumps > ends[j] - JUMP_WINDOW) & (jumps <= ends[j])).any()
                recent_second = ((jumps > ends[j + lag] - JUMP_WINDOW) & (jumps <= ends[j + lag])).any()
                label = "after a jump" if recent_first else "quiet" if not recent_second else None
                if label:
                    sums[label][0] += (r[j] - mean) * (r[j + lag] - mean)
                    sums[label][1] += 1
        for label, (total, n) in sums.items():
            conditional[label][lag] = {"acf": round(total / n / var, 3) if n else None, "pairs": n}
    return {
        "jumps": len(mid_response[0]),
        "mid_response": {h: round(float(np.mean(v)), 3) for h, v in mid_response.items()},
        "fundamental_response": {h: round(float(np.mean(v)), 3) for h, v in value_response.items()},
        "gap_rms_ticks": round(float(np.sqrt(np.mean(np.concatenate(gaps) ** 2))), 2),
        "gap_acf": {k: round(float(gap_acf[k - 1]), 3) for k in (1, 10, 50, 100, 200, 400)},
        "gap_half_life_steps": int(below[0] + 1) if below.size else None,
        "return_acf_after_jump_vs_quiet": conditional,
        "fundamental_return_acf": {
            q: [round(float(v), 3) for v in _acf([bar_returns(d["fundamental"], q) for d in days], len(LAGS))]
            for q in (BAR, 50)
        },
        "mid_return_acf": {
            q: [round(float(v), 3) for v in _acf([bar_returns(d["mids"], q) for d in days], len(LAGS))]
            for q in (BAR, 50)
        },
    }


# --- Lifecycle ---


def lifecycle(days: list[dict]) -> dict:
    kinds = sorted({k for d in days for k, _, _ in d["incoming"]})
    fills = sum(len(d["signs"]) for d in days)
    out = {"cancels_per_trade": None, "by_type": {}}
    cancels = 0
    for kind in kinds:
        exits = [(reason, life) for d in days for k, reason, life in d["exits"] if k == kind]
        incoming = [(limit, traded) for d in days for k, limit, traded in d["incoming"] if k == kind]
        limits = [traded for limit, traded in incoming if limit]
        counts = {reason: sum(r == reason for r, _ in exits) for reason in ("fill", "cancel", "close")}
        cancels += counts["cancel"]
        out["by_type"][kind] = {
            "orders": len(incoming),
            "resting_limit_orders": len(limits),
            "limit_orders_trading_on_arrival": round(float(np.mean(limits)), 3) if limits else None,
            "rested": len(exits),
            "exit_share": {r: round(c / len(exits), 3) for r, c in counts.items()} if exits else {},
            "median_life_filled": float(np.median([life for r, life in exits if r == "fill"] or [math.nan])),
            "median_life_cancelled": float(np.median([life for r, life in exits if r == "cancel"] or [math.nan])),
            "cancels_per_trade": round(counts["cancel"] / fills, 3),
        }
    out["cancels_per_trade"] = round(cancels / fills, 3)
    out["steps_with_an_empty_side"] = round(float(np.mean([d["empty_side"] for d in days])), 4)
    out["steps_with_spread_over_30"] = round(float(np.mean([d["wide_spread"] for d in days])), 4)
    return out


# --- Impact ---


class InProcessBot:
    """Runs one of our own strategies (never agent code) inside the simulation process."""

    timeout = 0.0
    disabled = False

    def __init__(self, on_step) -> None:
        self._on_step = on_step
        self._observation = None

    def send(self, observation, step):
        self._observation = observation

    def receive(self, deadline, step):
        return self._on_step(self._observation) or []

    def stats(self):
        return {"decisions": 0, "timeouts": 0, "skipped_steps": 0, "errors": 0, "disabled": False, "error_samples": []}


def metaorder(qty: int, duration: int, side: str):
    """Market orders for `qty` shares spread evenly over `duration` steps from IMPACT_START."""

    def on_step(obs):
        i = obs["step"] - IMPACT_START
        if not 0 <= i < duration:
            return []
        shares = (i + 1) * qty // duration - i * qty // duration
        return [{"type": "market", "side": side, "qty": shares}] if shares else []

    return on_step


def impact_day(
    seed: int, qty: int, duration: int, background: str | None = None, params: dict | None = None
) -> list[float]:
    """Signed mid move caused by the metaorder at completion and after RELAXATION steps."""
    side = BUY if seed % 2 == 0 else SELL
    horizons = [duration, *(duration + h for h in RELAXATION)]
    n_steps = IMPACT_START + horizons[-1] + 1

    def moves(bots):
        day = TradingDay(
            bots,
            seed=seed,
            n_steps=n_steps,
            limits=IMPACT_LIMITS,
            background_spec=background or DEFAULT_BACKGROUND,
            market_params=params,
        )
        mids = _mids(day.run()["prices"])
        return np.array([mids[IMPACT_START + h] - mids[IMPACT_START - 1] for h in horizons])

    sign = 1 if side == BUY else -1
    treated = moves({"probe": InProcessBot(metaorder(qty, duration, side))})
    return list(sign * (treated - moves({})))


def _exponent(means: dict[int, float]) -> float:
    positive = {q: m for q, m in means.items() if m > 0}
    if len(positive) < 3:
        return math.nan
    return float(np.polyfit(np.log(list(positive)), np.log(list(positive.values())), 1)[0])


def impact_summary(results: dict[tuple[int, int], list[list[float]]]) -> dict:
    out = {}
    rng = np.random.default_rng(0)
    for duration in IMPACT_DURATIONS:
        cells = {q: np.array(results[q, duration]) for q in IMPACT_SIZES}
        n = len(cells[IMPACT_SIZES[0]])
        boot = []
        for _ in range(500):
            idx = rng.integers(0, n, n)
            boot.append(_exponent({q: float(c[idx, 0].mean()) for q, c in cells.items()}))
        out[duration] = {
            "impact_at_completion": {q: str(estimate(list(c[:, 0]))) for q, c in cells.items()},
            "remaining_after": {
                h: {q: round(float(c[:, i + 1].mean() / c[:, 0].mean()), 2) for q, c in cells.items()}
                for i, h in enumerate(RELAXATION)
            },
            "exponent": round(_exponent({q: float(c[:, 0].mean()) for q, c in cells.items()}), 3),
            "exponent_95": [round(float(np.nanquantile(boot, x)), 3) for x in (0.025, 0.975)],
            "participation_per_step": {q: round(q / duration, 2) for q in IMPACT_SIZES},
        }
    return out


# --- Zoo ---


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


def zoo_day(seed: int, name: str) -> dict:
    strategy = oracle(lambda: day.fundamental.value) if name == ORACLE else ZOO[name]()
    day = TradingDay({"bot": InProcessBot(strategy)}, seed=seed, n_steps=N_STEPS)
    stats = day.run()["bots"]["bot"]
    return {"pnl": stats["pnl"], "volume": stats["volume"], "final_position": stats["final_position"]}


# --- Main ---


def _days(pool, seeds, background=None, params=None) -> list[dict]:
    n = len(seeds)
    return list(pool.map(simulate_day, seeds, [background] * n, [params] * n, chunksize=8))


def main(argv: list[str] | None = None) -> int:
    sections = ("signs", "discovery", "horizons", "impact", "lifecycle", "zoo", "decay")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, default=200)
    parser.add_argument("--impact-days", type=int, default=200, help="Days per metaorder size and duration")
    parser.add_argument("--seed", type=int, default=DEV_SEED)
    parser.add_argument("--sections", default=",".join(sections))
    parser.add_argument("--background", default=None, help="Another market: background spec (as in run_market.py)")
    parser.add_argument("--market-params", default=None, help="Another market: JSON or @path (as in run_market.py)")
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    chosen = args.sections.split(",")
    params = None
    if args.market_params:
        text = args.market_params
        params = json.loads(Path(text[1:]).read_text() if text.startswith("@") else text)
    custom = args.background is not None or params is not None
    if custom and {"horizons", "impact", "zoo"} & set(chosen):
        parser.error("--background and --market-params apply to the signs, discovery, lifecycle and decay sections")
    seeds = list(range(args.seed, args.seed + args.days))
    result: dict = {"seed": args.seed, "days": args.days, "background": args.background, "market_params": params}

    with ProcessPoolExecutor(args.jobs) as pool:
        needs_days = {"signs", "discovery", "lifecycle", "horizons", "decay"} & set(chosen)
        days = _days(pool, seeds, args.background, params) if needs_days else []
        if "signs" in chosen:
            result["signs"] = {
                "per_fill": sign_decomposition(days, per_order=False),
                "per_taker_order": sign_decomposition(days, per_order=True),
            }
            for name in () if custom else ("no momentum traders", "no fundamental traders"):
                ablated = _days(pool, seeds, *VARIANTS[name])
                result["signs"][name] = sign_decomposition(ablated, per_order=True)["by_lag"]
        if "decay" in chosen:
            result["decay"] = sign_decay(days)
        if "discovery" in chosen:
            result["discovery"] = discovery(days)
        if "lifecycle" in chosen:
            result["lifecycle"] = lifecycle(days)
        if "horizons" in chosen:
            result["horizons"] = {"fundamental, default market": horizon_acf(days, "fundamental")}
            for name, (background, params) in VARIANTS.items():
                variant = days if name == "default" else _days(pool, seeds, background, params)
                result["horizons"][name] = horizon_acf(variant, "mids")
                if params and "fundamental" in params:
                    result["horizons"][f"fundamental, {name}"] = horizon_acf(variant, "fundamental")
        if "impact" in chosen:
            cells = [(q, t) for q in IMPACT_SIZES for t in IMPACT_DURATIONS]
            impact_seeds = list(range(args.seed, args.seed + args.impact_days))
            results = {}
            for q, t in cells:
                n = len(impact_seeds)
                results[q, t] = list(pool.map(impact_day, impact_seeds, [q] * n, [t] * n, chunksize=8))
            result["impact"] = impact_summary(results)
        if "zoo" in chosen:
            result["zoo"] = {}
            for name in [*ZOO, ORACLE]:
                records = list(pool.map(zoo_day, seeds, [name] * len(seeds), chunksize=8))
                result["zoo"][name] = {
                    "pnl": str(estimate([r["pnl"] for r in records])),
                    "volume_per_day": round(float(np.mean([r["volume"] for r in records])), 1),
                    "mean_abs_final_position": round(float(np.mean([abs(r["final_position"]) for r in records])), 1),
                }

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "diagnostics.json").write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
