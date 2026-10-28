"""Market validation protocol, version 1.0: one scorecard per version of the market model.

The protocol (doc/validation-protocol.md) was fixed before the next change of the market model. Its
criteria are the constants below; changing one means a new protocol version.
- Tier A, must pass. No free lunch at stated horizons, from simple public strategies or from a
  round-trip manipulation; room for skill; a market that responds to orders; sound accounting; a
  two-sided book.
- Tier B, reported with 95% intervals over days. Labelled against a reference range from the
  literature where there is one: consistent (interval inside the range), inconsistent (interval
  outside) or inconclusive.
- Tier C, reported only: facts not expected of one synthetic stock within one session.

Each scorecard uses one validation block of seeds, VALIDATION_BASE + BLOCK_SIZE * block onwards, and
a block is used for exactly one reported scorecard (registry in the protocol document). Development
and diagnosis use other seeds (diagnose_market.py). Background-only days run in-process; the
strategies are our own, never agent code.

    python codeclash/arenas/marketclash/tools/validate_market.py --block 0 --label v1 --out logs/scorecards/v1
"""

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
sys.path.insert(0, str(TOOLS_DIR.parent / "runtime"))

from diagnose_market import (  # noqa: E402
    BAR,
    DEV_SEED,
    N_STEPS,
    ORACLE,
    ZOO,
    InProcessBot,
    InstrumentedDay,
    _exponent,
    bar_returns,
    day_record,
    discovery,
    horizon_acf,
    impact_day,
    lifecycle,
    oracle,
    sign_decomposition,
)
from evaluate import bootstrap_ci, estimate, paired  # noqa: E402
from market.background import DEFAULT_BACKGROUND  # noqa: E402
from market.orderbook import BUY, SELL  # noqa: E402
from market.simulation import TradingDay  # noqa: E402
from market_facts import EWMA_LAMBDA, _leverage, _power_law_exponent, _skew  # noqa: E402
from stylized_facts import _normalize, excess_kurtosis, hill_tail_index, within_day_acf  # noqa: E402

PROTOCOL_VERSION = "1.0"
VALIDATION_BASE = 10_000_000
BLOCK_SIZE = 100_000
DAYS = 200
RESAMPLES = 400
LEVEL = 0.95

# Tier A criteria.
A1_BAR_SIZES = (5, 10, 20, 50)
A1_LAGS = (1, 2, 3)
A1_BAND = 0.10
"""Every autocorrelation's 95% interval must lie inside (-A1_BAND, +A1_BAND)."""
PUBLIC_TAKERS = (
    "momentum, 5-step window",
    "momentum, 20-step window (baseline)",
    "momentum, 50-step window",
    "momentum, 100-step window",
    "mean reversion to a moving average (baseline)",
    "mean reversion to the opening price",
    "book-imbalance taker",
    "order-flow follower",
)
MARKET_MAKERS = ("starter bot", "naive market maker", "inventory-aware market maker")
ROUND_TRIPS = {
    f"round trip, {q} shares over {leg} + {leg} steps": (q, leg) for q, leg in ((20, 10), (50, 10), (50, 50))
}
ROUND_TRIP_START = 300
RESPONSE_SIZES = (4, 8, 16, 32, 64, 128)
RESPONSE_DURATIONS = (25, 100)
RESPONSE_MIN_SIZE = 16
"""Smaller metaorders move the mid by about a tick, too little to resolve in 200 days; they enter the exponent."""
MIN_TWO_SIDED = 0.99

# Tier B reference ranges (open intervals).
POSITIVE = (0.0, math.inf)
TAIL_INDEX_RANGE = (2.0, 5.0)
"""Cont (2001): the tail index of returns is finite, higher than two and less than five."""
IMPACT_EXPONENT_RANGE = (0.4, 0.7)
"""Metaorder impact exponents reported across markets (Toth et al. 2011)."""
SIGN_LAGS = (1, 10, 100)
CONDITIONAL_BAR = 5  # as C4 in market_facts.py
MARKOUT_STEPS = (10, 50)


# --- Simulation ---


class ProtocolDay(InstrumentedDay):
    """Also records the maker of each fill, self-trades and the average depth profile."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.makers: list[str] = []
        self.self_trades = 0
        self.depth = np.zeros(21)
        self._snapshots = 0
        self._last_snapshot = -1

    def reference(self):
        if self.step != self._last_snapshot:  # first call of a step: the book as the step starts
            self._last_snapshot = self.step
            self._snapshots += 1
            for side, best in ((BUY, self.book.best_bid()), (SELL, self.book.best_ask())):
                if best is not None:
                    for price, qty in self.book.depth(side, len(self.depth)):
                        if abs(best - price) < len(self.depth):
                            self.depth[abs(best - price)] += qty / 2
        return super().reference()

    def _settle(self, fill) -> None:
        super()._settle(fill)
        self.self_trades += fill.buyer == fill.seller
        self.makers.append(fill.seller if fill.aggressor == BUY else fill.buyer)


def protocol_day(seed: int, background: str | None, params: dict | None) -> dict:
    day = ProtocolDay(
        {},
        seed=seed,
        n_steps=N_STEPS,
        background_spec=background or DEFAULT_BACKGROUND,
        reveal_fundamental=True,
        market_params=params,
    )
    log = day.run()
    record = day_record(day, log)
    kinds = {t.name: t.kind for t in day.background}
    ids = np.array(record["taker_orders"])
    first = np.r_[True, ids[1:] != ids[:-1]] if ids.size else np.zeros(0, bool)
    record.update(
        {
            "order_signs": np.array(record["signs"])[first].tolist(),
            "fill_step": [s for s, _, _, _ in log["trades"]],
            "fill_price": [p for _, p, _, _ in log["trades"]],
            "fill_qty": [q for _, _, q, _ in log["trades"]],
            "maker_kinds": [kinds[m] for m in day.makers],
            "spreads": [a - b for b, a, _ in log["prices"] if b is not None and a is not None],
            "depth": (day.depth / day._snapshots).tolist(),
            "self_trades": day.self_trades,
            "net_position": sum(a.position for a in day.accounts.values()),
            "net_cash": sum(a.cash for a in day.accounts.values()),
            "background_pnl": {k: v["pnl"] for k, v in log["background"].items()},
        }
    )
    return record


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


def strategy_day(seed: int, name: str, background: str | None, params: dict | None) -> float:
    """Daily PnL of one of our strategies trading alone with the arena's limits."""
    if name == ORACLE:
        strategy = oracle(lambda: day.fundamental.value)
    elif name in ROUND_TRIPS:
        strategy = round_trip(*ROUND_TRIPS[name], BUY if seed % 2 == 0 else SELL)
    else:
        strategy = ZOO[name]()
    day = TradingDay(
        {"bot": InProcessBot(strategy)},
        seed=seed,
        n_steps=N_STEPS,
        background_spec=background or DEFAULT_BACKGROUND,
        market_params=params,
    )
    return day.run()["bots"]["bot"]["pnl"]


# --- Statistics ---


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


def _bar_volume(day: dict, n_bars: int) -> np.ndarray:
    bars = np.array(day["fill_step"]) // BAR - 1  # returns start at the end of the first bar
    volume = np.zeros(n_bars)
    ok = (bars >= 0) & (bars < n_bars)
    np.add.at(volume, bars[ok], np.array(day["fill_qty"])[ok])
    return volume


def _conditional_kurtosis(days: list[dict]) -> float:
    r = np.array([bar_returns(d["mids"], CONDITIONAL_BAR) for d in days])
    pooled = float(r.var())
    standardized = []
    for row in r:
        var = pooled
        for x in row:
            standardized.append(x / math.sqrt(var))
            var = EWMA_LAMBDA * var + (1 - EWMA_LAMBDA) * x * x
    return excess_kurtosis(np.array(standardized))


def core_stats(days: list[dict]) -> dict[str, float]:
    """Statistics with intervals: Tier A1 and the labelled Tier B facts."""
    out = {}
    for q in A1_BAR_SIZES:
        for k, v in zip(A1_LAGS, acf_at([bar_returns(d["mids"], q) for d in days], A1_LAGS), strict=True):
            out[f"acf q={q} lag={k}"] = v
    r = np.array([bar_returns(d["mids"], BAR) for d in days])
    abs_r = _normalize(np.abs(r))
    volume = _normalize(np.array([_bar_volume(d, r.shape[1]) for d in days]))
    out["excess kurtosis"] = excess_kurtosis(r.ravel())
    out["tail index"] = hill_tail_index(r.ravel())
    vol_acf = within_day_acf(abs_r, 10)
    for k in (1, 5, 10):
        out[f"|r| acf lag={k}"] = float(vol_acf[k - 1])
    out["volume-volatility corr"] = float(np.corrcoef(volume.ravel(), abs_r.ravel())[0, 1])
    out["conditional kurtosis"] = _conditional_kurtosis(days)
    signs = [np.array(d["order_signs"], float) for d in days]
    for k, v in zip(SIGN_LAGS, acf_at(signs, SIGN_LAGS), strict=True):
        out[f"sign acf lag={k}"] = v
    return out


def bootstrap(days: list[dict], statistic, resamples: int = RESAMPLES, seed: int = 0) -> dict[str, list[float]]:
    """Point value and 95% percentile interval of each statistic, resampling whole days."""
    point = statistic(days)
    rng = np.random.default_rng(seed)
    draws = [statistic([days[i] for i in rng.integers(0, len(days), len(days))]) for _ in range(resamples)]
    tail = (1 - LEVEL) / 2
    return {
        k: [
            point[k],
            float(np.quantile([d[k] for d in draws], tail)),
            float(np.quantile([d[k] for d in draws], 1 - tail)),
        ]
        for k in point
    }


def classify(low: float, high: float, reference: tuple[float, float]) -> str:
    lo, hi = reference
    if lo < low and high < hi:
        return "consistent"
    if high < lo or low > hi:
        return "inconsistent"
    return "inconclusive"


def maker_markouts(days: list[dict]) -> dict[str, dict[int, float]]:
    """Realized spread per share by maker type: what the maker earned against the mid h steps later."""
    totals: dict[str, dict[int, list[float]]] = {}
    for d in days:
        mids = np.asarray(d["mids"])
        for step, price, qty, sign, kind in zip(
            d["fill_step"], d["fill_price"], d["fill_qty"], d["signs"], d["maker_kinds"], strict=True
        ):
            for h in MARKOUT_STEPS:
                if step + h < N_STEPS:
                    entry = totals.setdefault(kind, {}).setdefault(h, [0.0, 0])
                    entry[0] += (
                        -sign * (mids[step + h] - price) * qty
                    )  # the taker's sign; the maker took the other side
                    entry[1] += qty
    return {kind: {h: round(s / n, 2) for h, (s, n) in by_h.items()} for kind, by_h in totals.items()}


def report_stats(days: list[dict]) -> dict:
    """Point values reported without labels (Tier B rest, Tier C)."""
    r5 = np.array([bar_returns(d["mids"], 5) for d in days])
    abs_r5 = _normalize(np.abs(r5))
    counts, volume = np.zeros((len(days), N_STEPS)), np.zeros((len(days), N_STEPS))
    for i, d in enumerate(days):
        np.add.at(counts[i], np.array(d["fill_step"]), 1)
        np.add.at(volume[i], np.array(d["fill_step"]), np.array(d["fill_qty"]))
    deseasoned = counts - counts.mean(axis=0, keepdims=True)
    volume_by_tenth = volume.reshape(len(days), 10, N_STEPS // 10).mean(axis=(0, 2))
    depth = np.mean([d["depth"] for d in days], axis=0)
    spreads = np.concatenate([d["spreads"] for d in days])
    split = sign_decomposition(days, per_order=True)["by_lag"][10]
    found = discovery(days)
    orders = lifecycle(days)
    return {
        "kurtosis_by_horizon": {
            q: round(excess_kurtosis(np.concatenate([bar_returns(d["mids"], q) for d in days])), 2) for q in (1, 10, 50)
        },
        "sign_acf_lag10_split": {k: v for k, v in split.items() if k != "per_type"},
        "discovery": {
            "mid_response": {h: found["mid_response"][h] for h in (10, 50, 100)},
            "fundamental_response": {h: found["fundamental_response"][h] for h in (10, 50, 100)},
            "gap_half_life_steps": found["gap_half_life_steps"],
            "gap_rms_ticks": found["gap_rms_ticks"],
        },
        "spread": {
            "median": float(np.median(spreads)),
            "mean": round(float(spreads.mean()), 2),
            "share_1_tick": round(float((spreads == 1).mean()), 3),
        },
        "depth_by_distance": [round(float(v), 2) for v in depth[:11]],
        "lifecycle": orders,
        "maker_realized_spread": maker_markouts(days),
        "activity": {
            "dispersion_index": round(float(counts.var() / counts.mean()), 2),
            "deseasoned_acf_lag1": round(acf_at(list(deseasoned), (1,))[0], 3),
        },
        "horizon_profile": horizon_acf(days, "mids"),
        "background_pnl_per_day": {
            k: round(float(np.mean([d["background_pnl"].get(k, 0.0) for d in days])), 2)
            for k in sorted({k for d in days for k in d["background_pnl"]})
        },
        "tier_c": {
            "skew of 50-step returns": round(_skew(np.concatenate([bar_returns(d["mids"], 50) for d in days])), 3),
            "leverage, mean corr(r, later |r|), k = 1..10": round(float(np.mean(_leverage(list(r5), list(abs_r5)))), 4),
            "|r| autocorrelation power-law exponent, lags 1..50": round(
                _power_law_exponent(within_day_acf(abs_r5, 50)), 2
            ),
            "volume in the first and last tenth / middle of the day": [
                round(float(volume_by_tenth[0] / volume_by_tenth[2:8].mean()), 2),
                round(float(volume_by_tenth[-1] / volume_by_tenth[2:8].mean()), 2),
            ],
            "distance of the depth peak from the best price (ticks)": int(np.argmax(depth)),
            "cancellations per trade": orders["cancels_per_trade"],
        },
    }


# --- Scorecard ---


def tier_a(days, core, pnl, impact, exponents) -> dict:
    checks = {}
    acfs = {k: v for k, v in core.items() if k.startswith("acf")}
    checks["A1 returns are not predictable at stated horizons"] = {
        "criterion": f"95% interval of the lag {A1_LAGS[0]}-{A1_LAGS[-1]} autocorrelation of q-step mid returns "
        f"inside ±{A1_BAND} for q in {A1_BAR_SIZES}",
        "measured": {k: [round(v, 3) for v in interval] for k, interval in acfs.items()},
        "pass": all(-A1_BAND < low and high < A1_BAND for _, low, high in acfs.values()),
    }

    def no_profit(names):
        level = 1 - (1 - LEVEL) / len(names)  # Bonferroni across the strategies
        out = {}
        for name in names:
            low, high = bootstrap_ci(pnl[name], level=level)
            out[name] = {"mean": round(float(np.mean(pnl[name])), 2), "interval": [round(low, 2), round(high, 2)]}
        return out, level

    takers, level = no_profit(PUBLIC_TAKERS)
    checks["A2 simple public strategies do not earn"] = {
        "criterion": f"no strategy's mean daily PnL significantly above zero ({level:.4f} intervals, Bonferroni)",
        "measured": takers,
        "pass": all(v["interval"][0] <= 0 for v in takers.values()),
    }
    trips, level = no_profit(list(ROUND_TRIPS))
    checks["A3 pushing the price and trading back does not earn"] = {
        "criterion": f"no round trip's mean daily PnL significantly above zero ({level:.4f} intervals, Bonferroni)",
        "measured": trips,
        "pass": all(v["interval"][0] <= 0 for v in trips.values()),
    }
    public = [*PUBLIC_TAKERS, *MARKET_MAKERS]
    best = max(public, key=lambda n: np.mean(pnl[n]))
    headroom = paired(pnl[ORACLE], pnl[best])
    checks["A4 there is room for skill"] = {
        "criterion": "the oracle earns significantly more than the best public strategy (paired over days)",
        "measured": {"oracle": str(estimate(pnl[ORACLE])), "best public": best, "difference": str(headroom)},
        "pass": headroom.low > 0,
    }
    response = {}
    ok = True
    for t in RESPONSE_DURATIONS:
        cells = {q: estimate([row[0] for row in impact[q, t]]) for q in RESPONSE_SIZES}
        ok &= all(c.low > 0 for q, c in cells.items() if q >= RESPONSE_MIN_SIZE) and exponents[t][1] > 0
        response[f"T={t}"] = {
            "impact": {q: str(c) for q, c in cells.items()},
            "exponent": [round(v, 3) for v in exponents[t]],
        }
    checks["A5 the price responds to orders, more to larger ones"] = {
        "criterion": f"for durations {RESPONSE_DURATIONS} steps: metaorder impact significantly positive for "
        f"{RESPONSE_MIN_SIZE} shares or more, and the impact exponent over sizes {RESPONSE_SIZES} significantly "
        "above zero",
        "measured": response,
        "pass": ok,
    }
    integrity = {
        "days with self-trades": sum(d["self_trades"] > 0 for d in days),
        "days where positions do not sum to zero": sum(d["net_position"] != 0 for d in days),
        "days where cash does not sum to zero": sum(d["net_cash"] != 0 for d in days),
    }
    checks["A6 accounting is sound"] = {
        "criterion": "no self-trades; positions and cash sum to zero over all participants on every day",
        "measured": integrity,
        "pass": not any(integrity.values()),
    }
    two_sided = 1 - float(np.mean([d["empty_side"] for d in days]))
    checks["A7 the book stays two-sided"] = {
        "criterion": f"both sides quoted on at least {MIN_TWO_SIDED:.0%} of steps",
        "measured": round(two_sided, 4),
        "pass": two_sided >= MIN_TWO_SIDED,
    }
    return checks


def impact_exponents(impact) -> dict[int, tuple[float, float, float]]:
    """Fitted impact exponent per duration, with a 95% interval resampling days."""
    rng = np.random.default_rng(0)
    out = {}
    for t in RESPONSE_DURATIONS:
        cells = {q: np.array(impact[q, t]) for q in RESPONSE_SIZES}
        n = len(cells[RESPONSE_SIZES[0]])
        boot = []
        for _ in range(RESAMPLES):
            idx = rng.integers(0, n, n)
            boot.append(_exponent({q: float(c[idx, 0].mean()) for q, c in cells.items()}))
        low, high = (float(np.nanquantile(boot, x)) for x in ((1 - LEVEL) / 2, (1 + LEVEL) / 2))
        out[t] = (_exponent({q: float(c[:, 0].mean()) for q, c in cells.items()}), low, high)
    return out


def tier_b(core, pnl, impact, exponents) -> dict:
    entries = {}

    def add(name, key, reference, source):
        value, low, high = core[key]
        entries[name] = {
            "value": round(value, 3),
            "interval": [round(low, 3), round(high, 3)],
            "reference": source,
            "label": classify(low, high, reference),
        }

    add("B1 excess kurtosis of 10-step returns", "excess kurtosis", POSITIVE, "> 0 (Cont 2001)")
    add("B1 tail index of 10-step returns (Hill, top 2.5%)", "tail index", TAIL_INDEX_RANGE, "2 to 5 (Cont 2001)")
    for k in (1, 5, 10):
        add(f"B3 |r| autocorrelation, lag {k}", f"|r| acf lag={k}", POSITIVE, "> 0 (volatility clustering)")
    add("B4 volume–|r| correlation", "volume-volatility corr", POSITIVE, "> 0 (Cont 2001)")
    add(
        "B5 excess kurtosis after EWMA standardization",
        "conditional kurtosis",
        POSITIVE,
        "> 0 (conditional heavy tails)",
    )
    for k in SIGN_LAGS:
        add(
            f"B6 order-sign autocorrelation, lag {k} (taker orders)",
            f"sign acf lag={k}",
            POSITIVE,
            "> 0, slowly decaying (Lillo & Farmer 2004)",
        )
    for t in RESPONSE_DURATIONS:
        cells = {q: np.array(impact[q, t]) for q in RESPONSE_SIZES}
        value, low, high = exponents[t]
        entries[f"B7 metaorder impact exponent, T = {t}"] = {
            "value": round(value, 3),
            "interval": [round(low, 3), round(high, 3)],
            "reference": "0.4 to 0.7 for metaorders shorter than the book's memory (Toth et al. 2011)",
            "label": classify(low, high, IMPACT_EXPONENT_RANGE),
        }
        entries[f"B8 impact remaining after 100 / 300 more steps, T = {t}, Q = {RESPONSE_SIZES[-1]}"] = {
            "value": [
                round(float(cells[RESPONSE_SIZES[-1]][:, i].mean() / cells[RESPONSE_SIZES[-1]][:, 0].mean()), 2)
                for i in (1, 2)
            ],
            "reference": None,
        }
    for name in MARKET_MAKERS:
        entries[f"B13 PnL/day: {name}"] = {"value": str(estimate(pnl[name])), "reference": None}
    return entries


def scorecard(days, pnl, impact, *, label: str, block: int | None, background, params) -> dict:
    core = bootstrap(days, core_stats)
    exponents = impact_exponents(impact)
    report = report_stats(days)
    a = tier_a(days, core, pnl, impact, exponents)
    card = {
        "protocol": PROTOCOL_VERSION,
        "market": label,
        "block": block,
        "seeds": [days[0]["seed"], days[-1]["seed"]],
        "days": len(days),
        "background": background or DEFAULT_BACKGROUND,
        "market_params": params,
        "tier_a_passed": all(c["pass"] for c in a.values()),
        "tier_a": a,
        "tier_b": tier_b(core, pnl, impact, exponents),
        "tier_b_reported": {k: v for k, v in report.items() if k != "tier_c"},
        "tier_c": report["tier_c"],
    }
    return json.loads(json.dumps(card, default=float))  # plain types, as when read back from the file


def _summary(name: str, measured) -> str:
    """One line of what a Tier A check measured."""
    if name.startswith("A1"):
        key, (value, low, high) = max(measured.items(), key=lambda kv: max(abs(kv[1][1]), abs(kv[1][2])))
        return f"furthest from zero: {key}, {value} ({low}, {high})"
    if name.startswith(("A2", "A3")):
        above = [
            f"{k}: {v['mean']:+.2f} ({v['interval'][0]:+.2f}, {v['interval'][1]:+.2f})" for k, v in measured.items()
        ]
        above = [line for line, v in zip(above, measured.values(), strict=True) if v["interval"][0] > 0]
        if above:
            return "above zero: " + "; ".join(above)
        k, v = max(measured.items(), key=lambda kv: kv[1]["mean"])
        return f"none above zero; highest {k}, {v['mean']:+.2f}"
    if name.startswith("A4"):
        return f"oracle {measured['oracle']}; minus {measured['best public']}: {measured['difference']}"
    if name.startswith("A5"):
        return "; ".join(
            f"{t} exponent {v['exponent'][0]} ({v['exponent'][1]}, {v['exponent'][2]})" for t, v in measured.items()
        )
    if name.startswith("A6"):
        return ", ".join(f"{v} {k}" for k, v in measured.items())
    return f"{measured:.2%} of steps"


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def render(card: dict) -> str:
    seeds = "development seeds" if card["block"] is None else f"validation block {card['block']}"
    lines = [
        f"# Market scorecard: {card['market']}",
        "",
        f"Protocol {card['protocol']} ([`doc/validation-protocol.md`](../doc/validation-protocol.md)); {seeds}, "
        f"seeds {card['seeds'][0]:,}–{card['seeds'][1]:,} ({card['days']} days). Background "
        f"`{card['background']}`, market parameters `{json.dumps(card['market_params'])}`.",
        "",
        f"**Tier A: {'all checks pass' if card['tier_a_passed'] else 'not passed'}.**",
        "",
        "| Check | Result | Measured | Criterion |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {name} | {'pass' if c['pass'] else '**fail**'} | {_summary(name, c['measured'])} | {c['criterion']} |"
        for name, c in card["tier_a"].items()
    ]
    lines += ["", "## Tier B", "", "| Fact | Value (95% interval) | Reference | Label |", "|---|---|---|---|"]
    for name, e in card["tier_b"].items():
        interval = f" ({e['interval'][0]}, {e['interval'][1]})" if "interval" in e else ""
        lines.append(f"| {_cell(name)} | {e['value']}{interval} | {e['reference'] or '—'} | {e.get('label', '—')} |")
    report = card["tier_b_reported"]
    found, orders = report["discovery"], report["lifecycle"]
    lines += [
        "",
        "Reported without a label:",
        f"- B2 excess kurtosis by horizon (steps): {report['kurtosis_by_horizon']}",
        f"- B6 order-sign autocorrelation at lag 10, by who traded the pair: {report['sign_acf_lag10_split']}",
        f"- B9 share of a fundamental jump in the mid after 10 / 50 / 100 steps: {found['mid_response']} (the "
        f"fundamental itself: {found['fundamental_response']}); the mid–fundamental gap falls to half its "
        f"autocorrelation after {found['gap_half_life_steps']} steps, RMS {found['gap_rms_ticks']} ticks",
        f"- B10 spread (ticks): {report['spread']}; mean depth at 0..10 ticks from the best price: "
        f"{report['depth_by_distance']}",
        f"- B11 cancellations per trade {orders['cancels_per_trade']}; limit orders trading on arrival: "
        + json.dumps({k: v["limit_orders_trading_on_arrival"] for k, v in orders["by_type"].items()}),
        f"- B12 makers' realized spread per share against the mid 10 / 50 steps later: "
        f"{report['maker_realized_spread']}",
        f"- B14 trades per step: {report['activity']}",
        f"- B15 lag-1 autocorrelation of q-step returns, by q: {report['horizon_profile']}",
        f"- B16 background PnL per day by type ($): {report['background_pnl_per_day']}",
    ]
    lines += ["", "## Tier C (reported only)", "", "| Fact | Value |", "|---|---|"]
    lines += [f"| {_cell(name)} | {value} |" for name, value in card["tier_c"].items()]
    lines += ["", "All values are in the JSON file next to this one.", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    seeds = parser.add_mutually_exclusive_group(required=True)
    seeds.add_argument("--block", type=int, help="Validation block; each is used for one reported scorecard")
    seeds.add_argument("--dev", action="store_true", help="Development seeds, for trying out a market version")
    parser.add_argument("--label", required=True, help="Name of the market version, e.g. v1")
    parser.add_argument("--background", default=None)
    parser.add_argument("--market-params", default=None, help="JSON or @path, as in run_market.py")
    parser.add_argument("--days", type=int, default=DAYS)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    params = None
    if args.market_params:
        text = args.market_params
        params = json.loads(Path(text[1:]).read_text() if text.startswith("@") else text)
    first = DEV_SEED if args.dev else VALIDATION_BASE + BLOCK_SIZE * args.block
    seeds = list(range(first, first + args.days))
    n = len(seeds)
    with ProcessPoolExecutor(args.jobs) as pool:
        days = list(pool.map(protocol_day, seeds, [args.background] * n, [params] * n, chunksize=8))
        for d, seed in zip(days, seeds, strict=True):
            d["seed"] = seed
        pnl = {}
        for name in [*PUBLIC_TAKERS, *MARKET_MAKERS, ORACLE, *ROUND_TRIPS]:
            pnl[name] = list(
                pool.map(strategy_day, seeds, [name] * n, [args.background] * n, [params] * n, chunksize=8)
            )
        impact = {}
        for q in RESPONSE_SIZES:
            for t in RESPONSE_DURATIONS:
                impact[q, t] = list(
                    pool.map(impact_day, seeds, [q] * n, [t] * n, [args.background] * n, [params] * n, chunksize=8)
                )
    card = scorecard(days, pnl, impact, label=args.label, block=args.block, background=args.background, params=params)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "scorecard.json").write_text(json.dumps(card, indent=1))
    (args.out / "scorecard.md").write_text(render(card))
    print(render(card))
    return 0 if card["tier_a_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
