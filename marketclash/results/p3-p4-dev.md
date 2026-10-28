# P3 and P4 on Development Seeds

Results of proposals [P3](../doc/proposals/p3-replenishing-liquidity.md) (replenishing limit orders)
and [P4](../doc/proposals/p4-learning-value-traders.md) (fundamental traders that learn). Each was
measured separately against the v1 + P1 baseline ([`p1-dev.md`](p1-dev.md)), as the proposals
specify:
- P1's dealers were re-fitted in every market (200 days from 5,500,000);
- the scorecards use `validate_market.py --dev` (200 days from 5,000,000).

The implementation was committed before measuring (`0524b42`); the default market is byte-identical
to v1's. Raw values: [`p34/`](p34/).

## Decisions: both rejected

| Adoption condition | P3 (α = 0.5) | P4 |
|---|---|---|
| A1's largest deviation (point estimate) below v1 + P1's 0.29 | **met**: 0.27 | **not met**: 0.33 |
| P3 only: it falls more than in the control | **met**: the control rises to 0.36 | — |
| No Tier A pass becomes a failure | **not met**: A2 fails (20-step momentum earns +5.44, interval +2.24 to +8.73); A5 fails (100-step metaorders of 16 shares: +4.10, interval −0.03 to +8.05) | **met** |

Both stay in the engine as options, off by default. The baseline stays v1 + P1.

**The P4 ablation would have met the rule.** Valuing at the current estimate rather than at the close
gives a largest deviation of 0.25 and loses no Tier A pass. P4 decides on the full version, as fixed
in advance, so the ablation is reported and not adopted.

## Results

| | v1 + P1 | **P3** | P3 control | P3 α = 0.25 | P3 α = 1.0 | **P4** | P4, value now | P4 noise 15 | P4 noise 60 |
|---|---|---|---|---|---|---|---|---|---|
| Re-fitted θ | 0.777 | 0.661 | 0.908 | 0.767 | 0.276 | 0.584 | 0.707 | 0.597 | 0.580 |
| A1 largest deviation | −0.29 | −0.27 | −0.36 | −0.29 | +0.35 | −0.33 | −0.25 | −0.34 | −0.38 |
| A2 | pass | **fail** | **fail** | pass | pass | pass | pass | pass | pass |
| A4 oracle minus best public ($/day) | +62.9 | +97.5 | +93.1 | +90.2 | +23.9 | +15.9 | +52.5 | +19.4 | +12.7 |
| A5 | pass | **fail** | pass | pass | pass | pass | pass | pass | pass |
| A7 two-sided | 99.51% | 99.87% | 99.84% | 99.82% | 99.89% | 99.88% | 99.66% | 99.87% | 99.88% |

A3 and A6 pass everywhere.

Lag-1 autocorrelation of q-step mid returns (B15):

| q (steps) | 1 | 2 | 5 | 10 | 20 | 50 | 100 |
|---|---|---|---|---|---|---|---|
| v1 + P1 | −0.23 | −0.26 | +0.04 | +0.24 | +0.25 | −0.26 | −0.39 |
| P3 | −0.26 | −0.19 | +0.02 | +0.14 | +0.20 | −0.11 | −0.40 |
| P3 control | −0.18 | −0.16 | +0.20 | +0.33 | +0.29 | −0.34 | −0.43 |
| **P4** | −0.24 | −0.29 | −0.08 | **+0.02** | **+0.01** | **−0.33** | −0.41 |
| P4, value now | −0.25 | −0.27 | −0.04 | +0.12 | +0.11 | −0.25 | −0.31 |

Selected Tier B values:

| | v1 + P1 | P3 | P4 |
|---|---|---|---|
| B9 share of a jump in the mid after 10 / 50 / 100 steps | 0.15 / 0.74 / 0.69 | 0.15 / 0.66 / 0.78 | **0.02 / 0.14 / 0.18** |
| B9 gap half-life (steps) | 27 | 33 | 62 |
| B6 order-sign memory, lag 10 | 0.034 | 0.072 | 0.022 |
| B1 excess kurtosis of 10-step returns | 7.3 | 36.5 | 16.8 |
| B3 \|r\| autocorrelation, lag 1 | 0.15 | 0.18 | 0.23 |
| B7 impact exponent, T = 25 / 100 | 0.92 / 0.93 | 0.99 / 2.02 | 0.97 / 1.53 |
| B10 depth at 0–3 ticks from the best | 3.2, 1.4, 1.3, 1.4 | 3.3, 1.9, 1.9, 2.0 | 3.5, 2.0, 2.0, 2.1 |
| B16 market makers / informed trader ($/day) | −1.8 / +27.6 | −54.8 / +32.4 | −36.4 / +5.5 |

## Pre-registered expectations against results

**P3:**
- **A1:** the largest deviation and 10–20-step autocorrelation fall (yes), and by more than in the
  control (yes).
- **A2, A5:** expected to keep passing. Both failed.
- **A7:** higher, as expected (99.51% → 99.87%).
- **B1:** lower kurtosis expected; it rose to 36.5.
- **B6:** unchanged expected; it doubled. Replenishing orders that used to trade on arrival now rest,
  which leaves more of the taker flow to momentum and fundamental traders.
- **B7:** more concave expected; it was not (0.99 and 2.02).
- **B10:** deeper book near the best price, as expected.

The concave impact and diffusive prices of Mastromatteo, Tóth & Bouchaud did not carry over to this
market at α = 0.5.

**P4:**
- **A1:** lower expected. Positive autocorrelation at 5–20 steps essentially vanished (10-step lag 1:
  0.24 → 0.02), but the 50-step reversal deepened (−0.26 → −0.33), so the largest deviation rose.
- **A4:** lower, as expected, and still passing (+15.9).
- **B9:** a much smaller share of a jump reaches the mid, as expected for a closing valuation (0.14
  after 50 steps).
- **B16:** the informed trader earns less, as expected (+27.6 → +5.5); fundamental traders do not
  earn more (+119).
- **B1 and B3:** lower expected; both rose.

## The reversal is now the binding problem

Across P1–P4, every variant that weakens the short-horizon trend leaves or deepens a reversal at 50
and 100 steps, and that reversal becomes A1's largest deviation:

| | v1 | v1 + P1 | P2 | P3 | P4 |
|---|---|---|---|---|---|
| 50-step return autocorrelation, lag 1 | +0.13 | −0.26 | −0.17 | −0.11 | −0.33 |
| 100-step return autocorrelation, lag 1 | −0.28 | −0.39 | −0.30 | −0.40 | −0.41 |

Two sources are plausible, and neither is tested yet:
1. **The fundamental itself reverts within the day.** It is an Ornstein–Uhlenbeck process with a
   half-life of about 140 steps, around a daily mean revealed by the opening price. Its own returns
   have autocorrelation −0.13 over 50 steps and −0.18 over 100 steps
   ([`diagnostics-v1.md`](diagnostics-v1.md)). In v1, faster reversion deepened the mid's 100-step
   reversal (−0.38) and slower reversion reduced it (−0.23). A price that tracks such a value inherits
   predictable reversals. The validation review asked independently what makes the hidden fundamental
   "economically fundamental": in Kyle (1985) and Glosten & Milgrom (1985), value is a martingale.
2. **Price deviations caused by order flow decay slowly.** Under P4 the gap between mid and valuation
   has a half-life of 62 steps, and a slowly decaying deviation produces negative autocorrelation at
   that horizon.

**The next step is a diagnostic, not another mechanism.** It would measure how much of the reversal
remains with a martingale fundamental (no intraday reversion), in v1 + P1 and under P4, and how fast
flow-driven deviations decay.
