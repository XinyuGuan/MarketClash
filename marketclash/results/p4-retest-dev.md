# P4 Re-test on v1 + P1 + P5

Re-test of [P4](../doc/proposals/p4-learning-value-traders.md) (fundamental traders that learn), under
its addendum 1, on the v1 + P1 + P5 baseline ([`p5-dev.md`](p5-dev.md)).
- The traders' model uses κ = 0, the market's value.
- P1's dealers were re-fitted in each market (200 days from 5,500,000).
- The scorecards use 200 development days from 5,000,000.

Raw values: [`p4r/`](p4r/).

## Decision: rejected

| Adoption condition (addendum 1) | Result |
|---|---|
| A1's largest deviation (point estimate) below the baseline's | **not met**: 0.258435 (50-step returns, lag 1) against 0.257675 (20-step returns, lag 3) |
| No Tier A pass becomes a failure | met |

The two values agree to three decimals, so the scorecards could not decide. They were recomputed
unrounded with `validate_market.core_stats` on the same 200 days. The difference, 0.0008, is far
inside the statistical uncertainty: the intervals are about ±0.03 wide. In substance P4 leaves A1's
largest deviation where it was.

## Results

| | v1 + P1 + P5 | **P4 re-test** | noise 15 | noise 60 |
|---|---|---|---|---|
| Re-fitted θ, ρ | 0.811, 0.136 | 0.792, 0.135 | 0.776, 0.139 | 0.807, 0.133 |
| A1 largest deviation | −0.258 (20-step, lag 3) | −0.258 (50-step, lag 1) | −0.232 (50-step, lag 1) | −0.247 (50-step, lag 1) |
| A2–A7 | pass | pass | pass | pass |
| A4 oracle minus best public ($/day) | +91.38 | +99.81 | +95.28 | +93.71 |
| A7 two-sided | 99.32% | 99.47% | 99.49% | 99.60% |

Lag-1 autocorrelation of q-step mid returns (B15):

| q (steps) | 1 | 2 | 5 | 10 | 20 | 50 | 100 |
|---|---|---|---|---|---|---|---|
| v1 + P1 + P5 | −0.24 | −0.27 | −0.02 | +0.18 | +0.23 | −0.23 | −0.30 |
| P4 re-test | −0.27 | −0.29 | −0.05 | **+0.09** | **+0.12** | **−0.26** | −0.25 |

The same pattern as in the first test: the 10–20-step trend roughly halves (10-step lag 1: 0.18 →
0.09), the 100-step reversal shrinks (−0.30 → −0.25), and the 50-step reversal deepens (−0.23 →
−0.26) and becomes the largest deviation.

Side effects (v1 + P1 + P5 → P4 re-test):
- **B1** kurtosis: 11.2 → 32.5 (interval 8–59).
- **B7** impact exponent: 0.89 → 0.99 at T = 25 and 0.81 → 1.30 at T = 100 (wide intervals).
- **B16** per day: market makers −49.80 → −100.57, fundamental traders +189.27 → +237.89. The naive
  market-maker strategy now loses significantly (−6.13).

## Expectations of addendum 1 against results

| Expected | Result |
|---|---|
| Positive autocorrelation at 5–20 steps falls towards zero | **partly**: it halves, to 0.09 and 0.12 |
| The 50-step reversal is the open question | it deepened, −0.23 → −0.26 |
| A4 passes with a smaller margin | **no**: the margin grew (+91.38 → +99.81) |
| A jump reaches the mid more slowly (B9) | **yes** at 10 steps (0.17 → 0.11); about the same by 50–100 steps |

## Where step 2 stands

Five mechanisms have been tested on the same development seeds; P1 and P5 were adopted.
- **Every tested change shifts the predictability rather than removing it.** Whatever weakens the
  10–20-step trend leaves or deepens a reversal at about 50 steps. A1's largest deviation has stayed
  between 0.26 and 0.29 since P1.
- **No simple strategy exploits what remains.** A2 passes on the baseline and in all three re-test
  markets.
- **The reference is no better.** ABIDES's standard configuration fails A1 at a similar size (0.24),
  and also fails A2 and A6 ([`abides-rmsc04.md`](abides-rmsc04.md)).
- **More mechanism searches would test against the same development days again.** That raises the
  chance of adopting a change that happens to fit those days.
