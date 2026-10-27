"""Extended market facts: the rest of Cont (2001) and regularities of the limit order book.

Complements stylized_facts.py (F1–F5). Simulates background-only days in-process (the impact
experiment adds our own probe trader; no submitted bots run here) on the held-out validation seeds,
and checks the criteria below, which were fixed before measuring. They describe qualitative features
of real markets reported in the empirical literature (Cont 2001; Lillo & Farmer 2004; Bouchaud,
Mezard & Potters 2002; Bouchaud et al., "Trades, Quotes and Prices", 2018).

Returns (mid-price log returns over bars of BAR steps, pairs within a day):
- C1 gain/loss asymmetry: large drops exceed large rises (skewness of 50-step returns significantly
  below zero: the upper end of a 95% bootstrap interval over days is negative).
- C2 leverage effect: returns are negatively correlated with later volatility (mean over k = 1..10 of
  corr(r_t, |r_t+k|) significantly below zero, same bootstrap).
- C3 long memory of volatility: the autocorrelation of |r| stays above the null band up to lag 50 and
  decays slowly (fitted power-law exponent below 0.5 over lags 1..50).
- C4 conditional heavy tails: returns divided by an EWMA volatility forecast keep excess kurtosis > 0.5.

Order book:
- M1 long memory of order signs: the autocorrelation of trade signs (+1 buyer-initiated, -1
  seller-initiated) is above the null band at lag 100 trades, with a power-law exponent in (0, 1).
- M2 square-root impact: the price impact of a metaorder of Q shares grows like Q^delta with delta in
  [0.3, 0.7], measured against the same day without the metaorder.
- M3 depth profile: the average depth is hump-shaped, largest some ticks away from the best price.
- M4 clustered activity: trades per step are over-dispersed (variance/mean > 1) and positively
  autocorrelated at lags 1..10 once the intraday pattern is removed.
- M5 intraday U-shape: volume and |mid change| in the first and last tenth of the day both exceed
  the middle half of the day.
- M6 cancellations: more orders are cancelled than trades occur (cancel-to-trade ratio > 1).

    python codeclash/arenas/marketclash/tools/market_facts.py --days 200 --out logs/facts/v1
"""

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

RUNTIME_DIR = Path(__file__).resolve().parents[1] / "runtime"
sys.path.insert(0, str(RUNTIME_DIR))

from market.orderbook import BUY, SELL, OrderBook  # noqa: E402
from market.simulation import TradingDay  # noqa: E402

VALIDATION_SEED = 4_000_000
N_STEPS = 1000
BAR = 5
LONG_LAGS = 50
SIGN_LAGS = 100
DEPTH_TICKS = 20
EWMA_LAMBDA = 0.94
IMPACT_SIZES = (2, 5, 10, 20, 40)
IMPACT_START, IMPACT_STEPS = 300, 50

# Criteria, fixed before measuring.
MAX_SKEW = 0.0  # C1
MAX_LEVERAGE = 0.0  # C2
MAX_VOL_MEMORY_EXPONENT = 0.5  # C3
MIN_CONDITIONAL_KURTOSIS = 0.5  # C4
SIGN_EXPONENT_RANGE = (0.0, 1.0)  # M1
IMPACT_EXPONENT_RANGE = (0.3, 0.7)  # M2
MIN_DISPERSION = 1.0  # M4
MIN_CANCEL_TO_TRADE = 1.0  # M6


class CountingBook(OrderBook):
    def __init__(self) -> None:
        super().__init__()
        self.cancelled = 0

    def cancel(self, owner, order_id):
        removed = super().cancel(owner, order_id)
        self.cancelled += int(removed)
        return removed

    def cancel_all(self, owner):
        removed = super().cancel_all(owner)
        self.cancelled += removed
        return removed


class Probe:
    """Our own metaorder trader: buys (or sells) `qty` shares, one share at evenly spaced steps."""

    timeout = 0.05
    disabled = False

    def __init__(self, qty: int, side: str) -> None:
        self.steps = {IMPACT_START + (i * IMPACT_STEPS) // qty for i in range(qty)}
        self.side = side
        self._step = 0

    def send(self, observation, step):
        self._step = step

    def receive(self, deadline, step):
        return [{"type": "market", "side": self.side, "qty": 1}] if self._step in self.steps else []

    def stats(self):
        return {"decisions": 0, "timeouts": 0, "skipped_steps": 0, "errors": 0, "disabled": False, "error_samples": []}


def _mids(prices: list[list]) -> list[float]:
    mids, last = [], None
    for bid, ask, _ in prices:
        if bid is not None and ask is not None:
            last = (bid + ask) / 2
        mids.append(last)
    first = next(m for m in mids if m is not None)
    return [first if m is None else m for m in mids]


def simulate_day(seed: int, market_params: dict | None) -> dict:
    """One background-only day with order-book instrumentation."""

    class Day(TradingDay):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.book = CountingBook()
            self.depth = {BUY: np.zeros(DEPTH_TICKS + 1), SELL: np.zeros(DEPTH_TICKS + 1)}
            self._snapshots = 0
            self._last_snapshot = -1

        def reference(self):
            if self.step != self._last_snapshot:  # first call of the step: the book as the step starts
                self._last_snapshot = self.step
                for side, best in ((BUY, self.book.best_bid()), (SELL, self.book.best_ask())):
                    if best is None:
                        continue
                    for price, qty in self.book.depth(side, DEPTH_TICKS + 1):
                        distance = best - price if side == BUY else price - best
                        if distance <= DEPTH_TICKS:
                            self.depth[side][distance] += qty
                self._snapshots += 1
            return super().reference()

    day = Day({}, seed=seed, n_steps=N_STEPS, market_params=market_params)
    log = day.run()
    return {
        "mids": _mids(log["prices"]),
        "spreads": [a - b for b, a, _ in log["prices"] if b is not None and a is not None],
        "trades": [[s, q, 1 if aggressor == BUY else -1] for s, _, q, aggressor in log["trades"]],
        "depth": ((day.depth[BUY] + day.depth[SELL]) / (2 * day._snapshots)).tolist(),
        "cancelled": day.book.cancelled,
    }


def impact_day(seed: int, qty: int, market_params: dict | None) -> float:
    """Signed mid move over the execution window caused by a metaorder, against the same day without it."""
    side = BUY if seed % 2 == 0 else SELL

    def window(bots):
        prices = TradingDay(bots, seed=seed, n_steps=IMPACT_START + IMPACT_STEPS + 1, market_params=market_params)
        mids = _mids(prices.run()["prices"])
        return mids[IMPACT_START + IMPACT_STEPS] - mids[IMPACT_START - 1]

    sign = 1 if side == BUY else -1
    return sign * (window({"probe": Probe(qty, side)}) - window({}))


def _acf(rows: list[np.ndarray], lags: int) -> np.ndarray:
    """Autocorrelation pooled over days, pairs within a day only."""
    flat = np.concatenate(rows)
    mean, var = flat.mean(), flat.var()
    out = []
    for k in range(1, lags + 1):
        num = sum(((r[:-k] - mean) * (r[k:] - mean)).sum() for r in rows if len(r) > k)
        den = sum(len(r) - k for r in rows if len(r) > k)
        out.append(num / den / var)
    return np.array(out)


def _power_law_exponent(acf: np.ndarray) -> float:
    lags = np.arange(1, len(acf) + 1)
    ok = acf > 0
    if ok.sum() < 3:
        return float("inf")
    slope = np.polyfit(np.log(lags[ok]), np.log(acf[ok]), 1)[0]
    return float(-slope)


def _skew(x: np.ndarray) -> float:
    z = (x - x.mean()) / x.std()
    return float((z**3).mean())


def _kurtosis(x: np.ndarray) -> float:
    z = (x - x.mean()) / x.std()
    return float((z**4).mean() - 3)


def _bootstrap_upper(rows: list, statistic, resamples: int = 500, seed: int = 0) -> float:
    """Upper end of the 95% interval of `statistic`, resampling whole days."""
    rng = np.random.default_rng(seed)
    values = [statistic([rows[i] for i in rng.integers(0, len(rows), len(rows))]) for _ in range(resamples)]
    return float(np.quantile(values, 0.975))


def _leverage(r_rows, abs_rows) -> list[float]:
    out = []
    for k in range(1, 11):
        x = np.concatenate([row[:-k] for row in r_rows])
        y = np.concatenate([row[k:] for row in abs_rows])
        out.append(float(np.corrcoef(x, y)[0, 1]))
    return out


def analyze(days: list[dict], impact: dict[int, list[float]]) -> dict:
    returns = [np.diff(np.log(np.array(d["mids"])[BAR - 1 :: BAR])) for d in days]
    r = np.array(returns)
    abs_r = np.abs(r) / np.abs(r).mean(axis=0, keepdims=True)
    abs_r = abs_r / abs_r.mean(axis=1, keepdims=True)
    null_band = 1.96 / math.sqrt(r.size)

    # C1: 50-step returns.
    r50_rows = [np.diff(np.log(np.array(d["mids"])[49::50])) for d in days]
    r50 = np.concatenate(r50_rows)
    skew_upper = _bootstrap_upper(r50_rows, lambda rows: _skew(np.concatenate(rows)))
    # C2: corr(r_t, |r_t+k|) pooled within days.
    leverage = _leverage(list(r), list(abs_r))
    pairs = list(zip(r, abs_r, strict=True))
    leverage_upper = _bootstrap_upper(
        pairs, lambda rows: float(np.mean(_leverage([a for a, _ in rows], [b for _, b in rows])))
    )
    # C3: long memory of |r|.
    vol_acf = _acf(list(abs_r), LONG_LAGS)
    # C4: returns standardized by an EWMA volatility forecast made from earlier bars.
    standardized = []
    pooled_var = float(r.var())
    for row in r:
        var = pooled_var
        for x in row:
            standardized.append(x / math.sqrt(var))
            var = EWMA_LAMBDA * var + (1 - EWMA_LAMBDA) * x * x
    standardized = np.array(standardized)

    # M1: trade signs.
    signs = [np.array([s for _, _, s in d["trades"]], dtype=float) for d in days]
    sign_acf = _acf(signs, SIGN_LAGS)
    sign_band = 1.96 / math.sqrt(sum(len(s) for s in signs))
    # M2: impact exponent.
    mean_impact = {q: float(np.mean(v)) for q, v in impact.items()}
    positive = {q: v for q, v in mean_impact.items() if v > 0}
    delta = (
        float(np.polyfit(np.log(list(positive)), np.log(list(positive.values())), 1)[0])
        if len(positive) >= 3
        else float("nan")
    )
    # M3: depth profile and spreads.
    depth = np.mean([d["depth"] for d in days], axis=0)
    spreads = np.concatenate([d["spreads"] for d in days])
    # M4/M5: activity per step.
    counts = np.zeros((len(days), N_STEPS))
    volume = np.zeros((len(days), N_STEPS))
    for i, d in enumerate(days):
        for step, qty, _ in d["trades"]:
            counts[i, step] += 1
            volume[i, step] += qty
    deseasoned = counts - counts.mean(axis=0, keepdims=True)
    count_acf = _acf(list(deseasoned), 10)
    abs_step = np.abs(np.diff(np.array([d["mids"] for d in days]), axis=1))
    tenth = N_STEPS // 10

    def u_shape(x: np.ndarray) -> dict:
        per_tenth = [float(x[:, i * tenth : (i + 1) * tenth].mean()) for i in range(10)]
        middle = float(np.mean(per_tenth[2:8]))
        return {"by_tenth": [round(v, 3) for v in per_tenth], "ok": per_tenth[0] > middle and per_tenth[-1] > middle}

    trades_total = sum(len(d["trades"]) for d in days)
    out = {
        "days": len(days),
        "C1_skew_50_step": round(_skew(r50), 3),
        "C1_skew_upper_95": round(skew_upper, 3),
        "C2_leverage_corr_k1_10": [round(v, 3) for v in leverage],
        "C2_mean_leverage_upper_95": round(leverage_upper, 4),
        "C3_abs_return_acf": [round(v, 3) for v in vol_acf],
        "C3_null_band": round(null_band, 3),
        "C3_exponent": round(_power_law_exponent(vol_acf), 3),
        "C4_conditional_kurtosis": round(_kurtosis(standardized), 2),
        "C4_unconditional_kurtosis": round(_kurtosis(r.ravel()), 2),
        "M1_sign_acf_lags_1_10_50_100": [round(float(sign_acf[k - 1]), 3) for k in (1, 10, 50, 100)],
        "M1_null_band": round(sign_band, 4),
        "M1_exponent": round(_power_law_exponent(sign_acf), 3),
        "M2_mean_impact_ticks": {q: round(v, 2) for q, v in mean_impact.items()},
        "M2_exponent": round(delta, 3),
        "M3_depth_by_distance": [round(v, 2) for v in depth],
        "M3_peak_distance": int(np.argmax(depth)),
        "M3_spread": {
            "median": float(np.median(spreads)),
            "mean": round(float(spreads.mean()), 2),
            "share_1_tick": round(float((spreads == 1).mean()), 3),
        },
        "M4_dispersion_index": round(float(counts.var() / counts.mean()), 2),
        "M4_count_acf_lags_1_10": [round(v, 3) for v in count_acf],
        "M5_volume": u_shape(volume),
        "M5_abs_mid_change": u_shape(abs_step),
        "M6_cancel_to_trade": round(sum(d["cancelled"] for d in days) / trades_total, 2),
    }
    out["checks"] = {
        "C1 gain/loss asymmetry": skew_upper < MAX_SKEW,
        "C2 leverage effect": leverage_upper < MAX_LEVERAGE,
        "C3 long memory of volatility": bool(vol_acf[-1] > null_band) and out["C3_exponent"] < MAX_VOL_MEMORY_EXPONENT,
        "C4 conditional heavy tails": out["C4_conditional_kurtosis"] > MIN_CONDITIONAL_KURTOSIS,
        "M1 long memory of order signs": bool(sign_acf[SIGN_LAGS - 1] > sign_band)
        and SIGN_EXPONENT_RANGE[0] < out["M1_exponent"] < SIGN_EXPONENT_RANGE[1],
        "M2 square-root impact": IMPACT_EXPONENT_RANGE[0] <= delta <= IMPACT_EXPONENT_RANGE[1],
        "M3 hump-shaped depth": out["M3_peak_distance"] > 0,
        "M4 clustered activity": out["M4_dispersion_index"] > MIN_DISPERSION
        and bool((count_acf > 1.96 / math.sqrt(counts.size)).all()),
        "M5 intraday U-shape": out["M5_volume"]["ok"] and out["M5_abs_mid_change"]["ok"],
        "M6 cancellations exceed trades": out["M6_cancel_to_trade"] > MIN_CANCEL_TO_TRADE,
    }
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, default=200)
    parser.add_argument("--impact-days", type=int, default=100, help="Days per metaorder size")
    parser.add_argument("--seed", type=int, default=VALIDATION_SEED)
    parser.add_argument("--market-params", default=None, help="JSON or @path, as in run_market.py")
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    params = None
    if args.market_params:
        text = args.market_params
        params = json.loads(Path(text[1:]).read_text() if text.startswith("@") else text)
    seeds = range(args.seed, args.seed + args.days)
    with ProcessPoolExecutor(args.jobs) as pool:
        days = list(pool.map(simulate_day, seeds, [params] * args.days))
        impact = {}
        for q in IMPACT_SIZES:
            impact_seeds = range(args.seed, args.seed + args.impact_days)
            impact[q] = list(pool.map(impact_day, impact_seeds, [q] * args.impact_days, [params] * args.impact_days))
    result = analyze(days, impact)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "market_facts.json").write_text(json.dumps(result, indent=1))
    for name, ok in result["checks"].items():
        print(f"{'pass' if ok else 'FAIL'}: {name}")
    print(json.dumps({k: v for k, v in result.items() if k != "checks"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
