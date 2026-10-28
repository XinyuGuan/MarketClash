# Market Calibration: Stylized Facts

Proposal validation (a): a market with only background traders should show the stylized facts of
asset returns (Cont, 2001). Tool: `codeclash/arenas/marketclash/tools/stylized_facts.py`; grid search:
`tools/calibrate_market.py`. Analysis in DEVLOG entry 011.

## Protocol

- Background traders plus one bot that never trades; returns of the mid price over bars of 10 steps
  (99 bars per day); autocorrelations use only pairs within a day.
- Absolute returns and volume are divided by their mean at the same bar of the day and by their mean
  over the same day before computing clustering and the volume correlation. A within-day shuffle,
  which must give about zero, is reported as the null.
- Criteria were fixed in the tool before measuring:

| | Fact | Criterion |
|---|---|---|
| F1 | No linear autocorrelation | \|ACF(r, k)\| < 0.1 for k = 1..10 |
| F2 | Heavy tails | excess kurtosis > 1 and Hill tail index (top 2.5%) in [2, 6] |
| F3 | Aggregational Gaussianity | kurtosis at 1 step > kurtosis at 50 steps |
| F4 | Volatility clustering | ACF(\|r\|, k) > 0.05 for k = 1..10 |
| F5 | Volume–volatility correlation | corr(volume, \|r\|) > 0.2 |

- Seeds: calibration from 3,000,000 (grid search and ablations), validation from 4,000,000 (used
  only for the final comparison).

## Validation result (200 held-out days)

| | Current market (v1) | Candidate |
|---|---|---|
| F1 | **fail**: ACF 0.36, 0.31, 0.20, … | pass: max \|ACF\| 0.056 |
| F2 | pass: kurtosis 4.5, tail index 3.67 | pass: kurtosis 36.6, tail index 2.29 |
| F3 | pass | pass |
| F4 | **fail**: \|r\| ACF 0.25 → 0.01 by lag 7 | **fail**: \|r\| ACF 0.12 → 0.00; above 0.05 only up to lag 3 |
| F5 | pass: 0.28 | pass: 0.28 |
| Mean \|mid − fundamental\| | 13.3 ticks | 6.1 ticks |
| Median spread | 5 ticks | 5 ticks |

Candidate (`calibration/candidate.json`):

```json
{"traders": {"mm": {"value_weight": 1.0, "value_noise_sd": 3.0}},
 "activity": {"sd": 1.0, "half_life": 300.0},
 "fundamental": {"sigma": 3.0}}
```

That is: background market makers center their quotes on a noisy estimate of the fundamental
(noise sd 3 ticks) instead of the mid; a latent activity process (mean-one log-OU, sd 1, half-life
300 steps) scales the fundamental's variance, its jump rate and the noise traders' order rate; and
the fundamental's per-step sd is 3 ticks instead of 2. All are off by default, and the default market
is byte-identical to the one the C6 tournament used.

## What drives the autocorrelation (calibration seeds, 100 days)

| Change from v1 | ACF(r) lags 1–3 |
|---|---|
| none | 0.35, 0.29, 0.15 |
| no momentum traders | 0.15, 0.18, 0.14 |
| no momentum or fundamental traders | 0.05, 0.06, 0.01 (but price ignores value) |
| market makers requote every step | **0.60**, 0.39, 0.15 |
| market makers learn from order flow (Kyle λ up to 3 ticks/share) | 0.39–0.47 at lag 1 for every λ |
| stronger informed traders | 0.21, 0.15, 0.00 |
| no fundamental jumps | 0.23, 0.20, 0.10 |
| **market makers anchored on value** (weight 1, noise 5) | −0.04, 0.01, −0.05 |

Every liquidity provider in v1 anchors on the current mid: noise traders place orders around it and
market makers center on it. Any order imbalance moves the mid, the quotes follow, and the move feeds
on itself, while the traders who know the value push the price towards it only gradually. Market
makers that react faster make the trend stronger, and so does learning from order flow (it also
chases price). What removes it is a liquidity provider anchored on value.

## Strategy landscape (reference strategies alone, 100 evaluation days)

| Strategy | v1 | Candidate |
|---|---|---|
| naive market maker | +13.12 | +18.01 |
| inventory-aware market maker | −0.20 | +11.06 |
| starter bot | +4.88 | +9.28 |
| mean reversion | −14.86 | −4.74 |
| momentum | +5.93 | **−30.28** |

In the efficient candidate market only liquidity provision earns (from noise traders), and momentum
is a heavy loser. That is realistic for naive short-horizon momentum, but it narrows the strategy
space.

## Status

This attempt added mechanisms until most checks passed. It is superseded by a review of how
established simulators build their background markets ([`doc/background-models.md`](../doc/background-models.md)):
the candidate below is not recommended, and the next step is a background model from the
literature, measured as is.

The step-0 diagnostics ([`diagnostics-v1.md`](diagnostics-v1.md)) refine the cause found by the
ablations above:
- news reaches the price slowly and then overshoots;
- resting liquidity follows the mid;
- momentum traders amplify the trend without setting its horizon.

## Open

- F4: clustering exists at short lags but does not persist. Days are 1,000 steps and independent,
  and the activity process mostly varies between days, which per-day normalization removes. Options:
  longer days, or a self-exciting (Hawkes-type) activity process.
- The candidate is not the default yet. Adopting it changes the market for every later experiment;
  the C6 results stay tied to v1.
