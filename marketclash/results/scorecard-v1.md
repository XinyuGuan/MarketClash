# Market scorecard: v1

Protocol 1.0 ([`doc/validation-protocol.md`](../doc/validation-protocol.md)); validation block 0, seeds 10,000,000–10,000,199 (200 days). Background `noise=10,mm=2,momentum=3,fundamental=5,informed=1`, market parameters `null`.

**Tier A: not passed.**

| Check | Result | Measured | Criterion |
|---|---|---|---|
| A1 returns are not predictable at stated horizons | **fail** | furthest from zero: acf q=20 lag=1, 0.441 (0.415, 0.465) | 95% interval of the lag 1-3 autocorrelation of q-step mid returns inside ±0.1 for q in (5, 10, 20, 50) |
| A2 simple public strategies do not earn | **fail** | above zero: momentum, 20-step window (baseline): +6.79 (+3.64, +9.82) | no strategy's mean daily PnL significantly above zero (0.9938 intervals, Bonferroni) |
| A3 pushing the price and trading back does not earn | pass | none above zero; highest round trip, 20 shares over 10 + 10 steps, -1.35 | no round trip's mean daily PnL significantly above zero (0.9833 intervals, Bonferroni) |
| A4 there is room for skill | pass | oracle +63.51 [+58.32, +68.58]; minus naive market maker: +52.20 [+45.66, +58.72] | the oracle earns significantly more than the best public strategy (paired over days) |
| A5 the price responds to orders, more to larger ones | pass | T=25 exponent 0.953 (0.885, 1.041); T=100 exponent 0.996 (0.877, 1.203) | for durations (25, 100) steps: metaorder impact significantly positive for 16 shares or more, and the impact exponent over sizes (4, 8, 16, 32, 64, 128) significantly above zero |
| A6 accounting is sound | pass | 0 days with self-trades, 0 days where positions do not sum to zero, 0 days where cash does not sum to zero | no self-trades; positions and cash sum to zero over all participants on every day |
| A7 the book stays two-sided | pass | 99.71% of steps | both sides quoted on at least 99% of steps |

## Tier B

| Fact | Value (95% interval) | Reference | Label |
|---|---|---|---|
| B1 excess kurtosis of 10-step returns | 19.388 (4.294, 35.198) | > 0 (Cont 2001) | consistent |
| B1 tail index of 10-step returns (Hill, top 2.5%) | 3.383 (3.06, 3.718) | 2 to 5 (Cont 2001) | consistent |
| B3 \|r\| autocorrelation, lag 1 | 0.265 (0.241, 0.287) | > 0 (volatility clustering) | consistent |
| B3 \|r\| autocorrelation, lag 5 | 0.061 (0.047, 0.076) | > 0 (volatility clustering) | consistent |
| B3 \|r\| autocorrelation, lag 10 | 0.03 (0.011, 0.046) | > 0 (volatility clustering) | consistent |
| B4 volume–\|r\| correlation | 0.291 (0.28, 0.303) | > 0 (Cont 2001) | consistent |
| B5 excess kurtosis after EWMA standardization | 20.381 (1.976, 43.075) | > 0 (conditional heavy tails) | consistent |
| B6 order-sign autocorrelation, lag 1 (taker orders) | -0.015 (-0.018, -0.012) | > 0, slowly decaying (Lillo & Farmer 2004) | inconsistent |
| B6 order-sign autocorrelation, lag 10 (taker orders) | 0.03 (0.027, 0.033) | > 0, slowly decaying (Lillo & Farmer 2004) | consistent |
| B6 order-sign autocorrelation, lag 100 (taker orders) | 0.006 (0.003, 0.009) | > 0, slowly decaying (Lillo & Farmer 2004) | consistent |
| B7 metaorder impact exponent, T = 25 | 0.953 (0.885, 1.041) | 0.4 to 0.7 for metaorders shorter than the book's memory (Toth et al. 2011) | inconsistent |
| B8 impact remaining after 100 / 300 more steps, T = 25, Q = 128 | [-0.09, 0.0] | — | — |
| B7 metaorder impact exponent, T = 100 | 0.996 (0.877, 1.203) | 0.4 to 0.7 for metaorders shorter than the book's memory (Toth et al. 2011) | inconsistent |
| B8 impact remaining after 100 / 300 more steps, T = 100, Q = 128 | [-0.13, 0.02] | — | — |
| B13 PnL/day: starter bot | +4.97 [+4.00, +5.93] | — | — |
| B13 PnL/day: naive market maker | +11.31 [+8.96, +13.50] | — | — |
| B13 PnL/day: inventory-aware market maker | -5.47 [-8.52, -2.64] | — | — |

Reported without a label:
- B2 excess kurtosis by horizon (steps): {'1': 91.73, '10': 19.39, '50': 4.72}
- B6 order-sign autocorrelation at lag 10, by who traded the pair: {'total': 0.0301, 'same trader': 0.0084, 'same type, other trader': 0.0189, 'different types': 0.0029}
- B9 share of a fundamental jump in the mid after 10 / 50 / 100 steps: {'10': 0.142, '50': 0.718, '100': 0.859} (the fundamental itself: {'10': 0.936, '50': 0.752, '100': 0.581}); the mid–fundamental gap falls to half its autocorrelation after 26 steps, RMS 20.45 ticks
- B10 spread (ticks): {'median': 5.0, 'mean': 5.4, 'share_1_tick': 0.129}; mean depth at 0..10 ticks from the best price: [3.63, 1.94, 1.79, 1.75, 1.73, 1.73, 1.75, 1.78, 1.75, 1.67, 1.68]
- B11 cancellations per trade 0.425; limit orders trading on arrival: {"fundamental": 0.628, "informed": null, "mm": 0.028, "momentum": null, "noise": 0.432}
- B12 makers' realized spread per share against the mid 10 / 50 steps later: {'noise': {'10': 0.3, '50': -3.96}, 'fundamental': {'10': 1.28, '50': 5.86}, 'mm': {'10': 1.89, '50': -0.4}}
- B14 trades per step: {'dispersion_index': 1.17, 'deseasoned_acf_lag1': 0.024}
- B15 lag-1 autocorrelation of q-step returns, by q: {'1': -0.187, '2': -0.108, '5': 0.155, '10': 0.356, '20': 0.441, '50': 0.128, '100': -0.266}
- B16 background PnL per day by type ($): {'fundamental': 78.96, 'informed': 22.19, 'mm': 4.89, 'momentum': -36.14, 'noise': -69.9}

## Tier C (reported only)

| Fact | Value |
|---|---|
| skew of 50-step returns | 0.178 |
| leverage, mean corr(r, later \|r\|), k = 1..10 | 0.0062 |
| \|r\| autocorrelation power-law exponent, lags 1..50 | 1.63 |
| volume in the first and last tenth / middle of the day | [0.96, 1.0] |
| distance of the depth peak from the best price (ticks) | 0 |
| cancellations per trade | 0.425 |

All values are in the JSON file next to this one.
