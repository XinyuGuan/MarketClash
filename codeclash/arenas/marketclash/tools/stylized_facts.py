"""Stylized-facts check of the MarketClash market (proposal validation (a)).

Simulates days with only the background traders (plus a bot that never trades), turns the mid price into
returns over bars of a few steps, and tests the stylized facts of Cont (2001) against criteria fixed
in this file before any result was seen:

- F1 no linear autocorrelation of returns;
- F2 heavy tails;
- F3 aggregational Gaussianity (tails thin out as the horizon grows);
- F4 volatility clustering (autocorrelation of absolute returns);
- F5 volume and volatility are positively correlated.

Days are independent, so autocorrelations only use pairs within a day. Absolute returns and volume are
first divided by their mean at the same bar of the day (the deterministic intraday pattern: the book
forms at the open) and by their mean over the same day (days differ in overall activity). Either would
otherwise pass for clustering: a within-day shuffle of the series must give an autocorrelation near
zero, and is reported as the null.

    python codeclash/arenas/marketclash/tools/stylized_facts.py --days 200 --seed 3000000
"""

import argparse
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluate import BASELINES_DIR, CHUNK_DAYS, DEFAULT_JOBS, RUNTIME_DIR  # noqa: E402

CALIBRATION_SEED = 3_000_000
VALIDATION_SEED = 4_000_000
"""Calibration tunes on the first seed set; only the second one, never used for tuning, validates."""
BAR = 10  # steps per bar
HORIZONS = (1, 5, 10, 25, 50)
LAGS = 10

# Criteria, fixed before measuring (Cont 2001, intraday returns).
MAX_ABS_RETURN_ACF = 0.1  # F1: |ACF(r, k)| below this for k = 1..LAGS
MIN_EXCESS_KURTOSIS = 1.0  # F2
TAIL_INDEX_RANGE = (2.0, 6.0)  # F2: Hill estimate on the top 2.5% of |r|
MIN_ABS_RETURN_ACF = 0.05  # F4: ACF(|r|, k) above this for k = 1..LAGS
MIN_VOLUME_VOLATILITY_CORR = 0.2  # F5


def _run_chunk(seed: int, n_days: int, extra: list[str], workdir: Path, runtime: Path) -> list[dict]:
    cmd = [sys.executable, "run_market.py", "--agent", f"idle={BASELINES_DIR / 'noop.py'}", "--sims", str(n_days)]
    cmd += ["--seed", str(seed), "--reveal-fundamental", "--output", str(workdir / "results.json"), *extra]
    subprocess.run(cmd, cwd=runtime, check=True, capture_output=True)
    days = []
    for i in range(n_days):
        log = json.loads((workdir / "days" / f"day_{i}.json").read_text())
        days.append({"prices": log["prices"], "trades": log["trades"], "fundamental": log["fundamental"]})
    return days


def simulate(
    days: int, seed: int, extra: list[str], jobs: int = DEFAULT_JOBS, runtime: Path = RUNTIME_DIR
) -> list[dict]:
    with tempfile.TemporaryDirectory(prefix="marketclash-facts-") as tmp, ThreadPoolExecutor(jobs) as pool:
        starts = range(seed, seed + days, CHUNK_DAYS)
        futures = [
            pool.submit(_run_chunk, s, min(CHUNK_DAYS, seed + days - s), extra, Path(tmp) / str(s), runtime)
            for s in starts
        ]
        return [day for f in futures for day in f.result()]


def _mid_path(prices: list[list]) -> np.ndarray:
    mids, last = [], None
    for bid, ask, _ in prices:
        if bid is not None and ask is not None:
            last = (bid + ask) / 2
        mids.append(last)
    first = next(m for m in mids if m is not None)
    return np.array([first if m is None else m for m in mids], dtype=float)


def bar_returns(days: list[dict], horizon: int) -> np.ndarray:
    """Log mid returns over non-overlapping bars of `horizon` steps; shape (days, bars)."""
    rows = []
    for day in days:
        mid = _mid_path(day["prices"])
        sampled = mid[horizon - 1 :: horizon]
        rows.append(np.diff(np.log(sampled)))
    return np.array(rows)


def bar_volume(days: list[dict], horizon: int, n_bars: int) -> np.ndarray:
    rows = np.zeros((len(days), n_bars))
    for i, day in enumerate(days):
        for step, _, qty, _ in day["trades"]:
            bar = step // horizon - 1  # returns start at the end of the first bar
            if 0 <= bar < n_bars:
                rows[i, bar] += qty
    return rows


def within_day_acf(x: np.ndarray, lags: int) -> np.ndarray:
    """Autocorrelation pooled over days, using only pairs inside the same day."""
    centered = x - x.mean()
    var = (centered**2).mean()
    return np.array([(centered[:, :-k] * centered[:, k:]).mean() / var for k in range(1, lags + 1)])


def excess_kurtosis(x: np.ndarray) -> float:
    z = (x - x.mean()) / x.std()
    return float((z**4).mean() - 3)


def hill_tail_index(x: np.ndarray, fraction: float = 0.025) -> float:
    a = np.sort(np.abs(x[x != 0]))[::-1]
    k = max(int(len(a) * fraction), 10)
    return float(1 / np.mean(np.log(a[:k] / a[k])))


def _normalize(x: np.ndarray) -> np.ndarray:
    """Divide by the mean at each bar of the day, then by each day's mean."""
    x = x / np.maximum(x.mean(axis=0, keepdims=True), 1e-12)
    return x / np.maximum(x.mean(axis=1, keepdims=True), 1e-12)


def analyze(days: list[dict]) -> dict:
    r = bar_returns(days, BAR)
    abs_r = _normalize(np.abs(r))
    volume = _normalize(bar_volume(days, BAR, r.shape[1]))
    rng = np.random.default_rng(0)
    shuffled = np.array([rng.permutation(row) for row in abs_r])
    kurtosis = {h: excess_kurtosis(bar_returns(days, h).ravel()) for h in HORIZONS}
    spreads = [ask - bid for day in days for bid, ask, _ in day["prices"] if bid is not None and ask is not None]
    one_sided = sum(bid is None or ask is None for day in days for bid, ask, _ in day["prices"])
    tracking = [abs(m - f) for day in days for m, f in zip(_mid_path(day["prices"]), day["fundamental"], strict=True)]
    out = {
        "days": len(days),
        "bars_per_day": r.shape[1],
        "return_acf": within_day_acf(r, LAGS).round(3).tolist(),
        "abs_return_acf": within_day_acf(abs_r, LAGS).round(3).tolist(),
        "abs_return_acf_shuffled": within_day_acf(shuffled, LAGS).round(3).tolist(),
        "excess_kurtosis_by_horizon": {h: round(k, 2) for h, k in kurtosis.items()},
        "tail_index": round(hill_tail_index(r.ravel()), 2),
        "volume_volatility_corr": round(float(np.corrcoef(volume.ravel(), abs_r.ravel())[0, 1]), 3),
        "null_band": round(1.96 / np.sqrt(r.size), 3),
        "spread_median": float(np.median(spreads)),
        "spread_mean": round(float(np.mean(spreads)), 2),
        "one_sided_steps_per_day": round(one_sided / len(days), 2),
        "trades_per_day": round(sum(len(d["trades"]) for d in days) / len(days), 1),
        "mean_abs_mid_minus_fundamental": round(float(np.mean(tracking)), 2),
    }
    k = out["excess_kurtosis_by_horizon"]
    out["checks"] = {
        "F1 no linear autocorrelation": max(abs(a) for a in out["return_acf"]) < MAX_ABS_RETURN_ACF,
        "F2 heavy tails": k[BAR] > MIN_EXCESS_KURTOSIS
        and TAIL_INDEX_RANGE[0] <= out["tail_index"] <= TAIL_INDEX_RANGE[1],
        "F3 aggregational Gaussianity": k[HORIZONS[0]] > k[HORIZONS[-1]],
        "F4 volatility clustering": min(out["abs_return_acf"]) > MIN_ABS_RETURN_ACF,
        "F5 volume-volatility correlation": out["volume_volatility_corr"] > MIN_VOLUME_VOLATILITY_CORR,
    }
    return out


def render(result: dict, title: str) -> str:
    lines = [f"## {title}", "", f"{result['days']} days, {result['bars_per_day']} bars of {BAR} steps per day.", ""]
    lines += [f"- {'pass' if ok else '**fail**'}: {name}" for name, ok in result["checks"].items()]
    lines += [
        "",
        f"- return ACF, lags 1–{LAGS}: {result['return_acf']}",
        f"- |return| ACF, lags 1–{LAGS}: {result['abs_return_acf']} (shuffled within days: "
        f"{result['abs_return_acf_shuffled']}; 95% null band ±{result['null_band']})",
        f"- excess kurtosis by horizon (steps): {result['excess_kurtosis_by_horizon']}; Hill tail index "
        f"{result['tail_index']}",
        f"- volume–|return| correlation: {result['volume_volatility_corr']}",
        f"- spread median {result['spread_median']} ticks (mean {result['spread_mean']}); one-sided book "
        f"{result['one_sided_steps_per_day']} steps/day; {result['trades_per_day']} trades/day; mean "
        f"|mid − fundamental| {result['mean_abs_mid_minus_fundamental']} ticks",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, default=200)
    parser.add_argument("--seed", type=int, default=CALIBRATION_SEED)
    parser.add_argument("--jobs", type=int, default=DEFAULT_JOBS)
    parser.add_argument("--title", default="Stylized facts")
    parser.add_argument("--json", type=Path, help="Write the metrics to this file")
    parser.add_argument("runner_args", nargs="*", help="Extra run_market.py arguments, after --")
    args = parser.parse_args(argv)
    result = analyze(simulate(args.days, args.seed, args.runner_args, args.jobs))
    print(render(result, args.title))
    if args.json:
        args.json.write_text(json.dumps(result, indent=1))
    return 0 if all(result["checks"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
