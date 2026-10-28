# Market scorecard: v2

Protocol 1.0 ([`doc/validation-protocol.md`](../doc/validation-protocol.md)); validation block 1, seeds 10,100,000–10,100,199 (200 days). Background `noise=10,mm=2,momentum=3,fundamental=5,informed=1`, market parameters `{"fundamental": {"kappa": 0.0}, "traders": {"mm": {"belief_impact": 0.8105, "flow_persistence": 0.1364}}}`.

**Tier A: not passed.**

| Check | Result | Measured | Criterion |
|---|---|---|---|
| A1 returns are not predictable at stated horizons | **fail** | furthest from zero: acf q=20 lag=3, -0.267 (-0.301, -0.233) | 95% interval of the lag 1-3 autocorrelation of q-step mid returns inside ±0.1 for q in (5, 10, 20, 50) |
| A2 simple public strategies do not earn | pass | none above zero; highest mean reversion to the opening price, -15.48 | no strategy's mean daily PnL significantly above zero (0.9938 intervals, Bonferroni) |
| A3 pushing the price and trading back does not earn | pass | none above zero; highest round trip, 20 shares over 10 + 10 steps, -1.82 | no round trip's mean daily PnL significantly above zero (0.9833 intervals, Bonferroni) |
| A4 there is room for skill | pass | oracle +91.31 [+86.24, +96.29]; minus starter bot: +92.49 [+86.68, +98.13] | the oracle earns significantly more than the best public strategy (paired over days) |
| A5 the price responds to orders, more to larger ones | **fail** | T=25 exponent 0.84 (0.726, 0.976); T=100 exponent 1.206 (0.829, 1.868) | for durations (25, 100) steps: metaorder impact significantly positive for 16 shares or more, and the impact exponent over sizes (4, 8, 16, 32, 64, 128) significantly above zero |
| A6 accounting is sound | pass | 0 days with self-trades, 0 days where positions do not sum to zero, 0 days where cash does not sum to zero | no self-trades; positions and cash sum to zero over all participants on every day |
| A7 the book stays two-sided | pass | 99.37% of steps | both sides quoted on at least 99% of steps |

## Tier B

| Fact | Value (95% interval) | Reference | Label |
|---|---|---|---|
| B1 excess kurtosis of 10-step returns | 19.036 (9.566, 26.323) | > 0 (Cont 2001) | consistent |
| B1 tail index of 10-step returns (Hill, top 2.5%) | 2.759 (2.244, 3.352) | 2 to 5 (Cont 2001) | consistent |
| B3 \|r\| autocorrelation, lag 1 | 0.16 (0.141, 0.179) | > 0 (volatility clustering) | consistent |
| B3 \|r\| autocorrelation, lag 5 | 0.055 (0.035, 0.074) | > 0 (volatility clustering) | consistent |
| B3 \|r\| autocorrelation, lag 10 | -0.004 (-0.02, 0.015) | > 0 (volatility clustering) | inconclusive |
| B4 volume–\|r\| correlation | 0.263 (0.248, 0.28) | > 0 (Cont 2001) | consistent |
| B5 excess kurtosis after EWMA standardization | 7.41 (5.743, 9.162) | > 0 (conditional heavy tails) | consistent |
| B6 order-sign autocorrelation, lag 1 (taker orders) | -0.02 (-0.023, -0.018) | > 0, slowly decaying (Lillo & Farmer 2004) | inconsistent |
| B6 order-sign autocorrelation, lag 10 (taker orders) | 0.039 (0.036, 0.042) | > 0, slowly decaying (Lillo & Farmer 2004) | consistent |
| B6 order-sign autocorrelation, lag 100 (taker orders) | -0.003 (-0.006, -0.001) | > 0, slowly decaying (Lillo & Farmer 2004) | inconsistent |
| B7 metaorder impact exponent, T = 25 | 0.84 (0.726, 0.976) | 0.4 to 0.7 for metaorders shorter than the book's memory (Toth et al. 2011) | inconsistent |
| B8 impact remaining after 100 / 300 more steps, T = 25, Q = 128 | [-0.15, -0.0] | — | — |
| B7 metaorder impact exponent, T = 100 | 1.206 (0.829, 1.868) | 0.4 to 0.7 for metaorders shorter than the book's memory (Toth et al. 2011) | inconsistent |
| B8 impact remaining after 100 / 300 more steps, T = 100, Q = 128 | [0.11, 0.11] | — | — |
| B13 PnL/day: starter bot | -1.18 [-3.37, +0.79] | — | — |
| B13 PnL/day: naive market maker | -6.21 [-10.07, -2.57] | — | — |
| B13 PnL/day: inventory-aware market maker | -13.10 [-14.40, -11.76] | — | — |

Reported without a label:
- B2 excess kurtosis by horizon (steps): {'1': 84.24, '10': 19.04, '50': 1.15}
- B6 order-sign autocorrelation at lag 10, by who traded the pair: {'total': 0.0388, 'same trader': 0.0134, 'same type, other trader': 0.0301, 'different types': -0.0047}
- B9 share of a fundamental jump in the mid after 10 / 50 / 100 steps: {'10': 0.179, '50': 0.785, '100': 0.941} (the fundamental itself: {'10': 0.999, '50': 1.019, '100': 1.013}); the mid–fundamental gap falls to half its autocorrelation after 33 steps, RMS 31.03 ticks
- B10 spread (ticks): {'median': 6.0, 'mean': 7.02, 'share_1_tick': 0.117}; mean depth at 0..10 ticks from the best price: [3.13, 1.3, 1.27, 1.29, 1.29, 1.29, 1.29, 1.28, 1.23, 1.12, 1.12]
- B11 cancellations per trade 0.312; limit orders trading on arrival: {"fundamental": 0.607, "informed": null, "mm": 0.135, "momentum": null, "noise": 0.419}
- B12 makers' realized spread per share against the mid 10 / 50 steps later: {'noise': {'10': -1.7, '50': -6.11}, 'fundamental': {'10': 0.65, '50': 8.34}, 'mm': {'10': 0.88, '50': -2.26}}
- B14 trades per step: {'dispersion_index': 1.21, 'deseasoned_acf_lag1': 0.015}
- B15 lag-1 autocorrelation of q-step returns, by q: {'1': -0.272, '2': -0.261, '5': -0.061, '10': 0.145, '20': 0.174, '50': -0.242, '100': -0.264}
- B16 background PnL per day by type ($): {'fundamental': 188.82, 'informed': 39.03, 'mm': -53.81, 'momentum': -47.0, 'noise': -127.04}

## Tier C (reported only)

| Fact | Value |
|---|---|
| skew of 50-step returns | 0.072 |
| leverage, mean corr(r, later \|r\|), k = 1..10 | -0.0067 |
| \|r\| autocorrelation power-law exponent, lags 1..50 | 1.45 |
| volume in the first and last tenth / middle of the day | [0.92, 1.0] |
| distance of the depth peak from the best price (ticks) | 0 |
| cancellations per trade | 0.312 |

All values are in the JSON file next to this one.
