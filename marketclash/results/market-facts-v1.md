# Extended Market Facts of the v1 Market

The remaining facts of Cont (2001) and six regularities of the limit order book, measured on the
default (v1) market with background traders only. Tool: `codeclash/arenas/marketclash/tools/market_facts.py`
(criteria fixed in the file before the run). Data: 200 validation days from seed 4,000,000; the
impact experiment uses 100 days per metaorder size. Raw values: [`market-facts-v1.json`](market-facts-v1.json).
Companion: F1–F5 in [`calibration.md`](calibration.md).

One change after a 10-day smoke run, before the full run: C1 and C2 first only required the
statistic to be below zero, which a symmetric model passes half the time by chance. They now require
significance (the upper end of a 95% bootstrap interval over days below zero). This makes the
criteria stricter.

| | Fact | Result | Measured |
|---|---|---|---|
| C1 | Gain/loss asymmetry | **fail** | skewness of 50-step returns −0.04, 95% upper bound +0.23 (not significant) |
| C2 | Leverage effect | **fail** | mean corr(r, later \|r\|) −0.01, upper bound +0.003 (not significant) |
| C3 | Long memory of volatility | **fail** | ACF of \|r\| (5-step bars) 0.16, 0.09, 0.03, 0.01 at lags 1, 5, 10, 20; ≈0 from lag 30; fitted exponent 1.6 |
| C4 | Conditional heavy tails | pass | excess kurtosis 3.3 after EWMA standardization (9.6 before) |
| M1 | Long memory of order signs | pass | sign ACF 0.19, 0.04, 0.03, 0.011 at lags 1, 10, 50, 100 (null band 0.003); exponent 0.34 |
| M2 | Square-root impact | **fail** | impact 0.4, 1.5, 2.6, 5.5, 11.6 ticks for 2, 5, 10, 20, 40 shares: exponent 1.11 (linear, not concave) |
| M3 | Hump-shaped depth | **fail** | depth largest at the best price (3.6 shares), then flat at about 1.8 and slowly falling |
| M4 | Clustered activity | pass (weakly) | trades per step: variance/mean 1.17; deseasonalized ACF 0.02–0.03 at lags 1–10 |
| M5 | Intraday U-shape | **fail** | volume and \|mid change\| flat across the day, slightly lower at the open |
| M6 | Cancellations exceed trades | **fail** | 0.42 cancellations per trade |

Spread: median 5 ticks, 12.7% of steps at 1 tick.

Notes:
- M1 passes partly mechanically: one aggressive order that walks several resting orders produces
  several same-sign trades in a row (lag 1). The positive autocorrelation at long lags comes from
  traders who keep pushing in one direction.
- M3's flat profile follows from noise traders placing orders uniformly within ±20 ticks of the mid.
  M6's low ratio follows from background traders that rarely cancel.
- C1 and C2 cannot appear in this model: the fundamental's jumps and all traders are symmetric
  between buying and selling.
