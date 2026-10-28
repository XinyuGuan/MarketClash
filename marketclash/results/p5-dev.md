# P5 on Development Seeds: A Fundamental That Does Not Revert Within the Day

Results of proposal [P5](../doc/proposals/p5-martingale-fundamental.md), measured as it specifies.
- The baseline is v1 + P1 ([`p1-dev.md`](p1-dev.md)).
- P1's dealers were re-fitted on 200 days from 5,500,000. With κ = 0 the fit gives θ = 0.811 and
  ρ = 0.136.
- The scorecards use 200 development days from 5,000,000.

Raw values: [`p5/`](p5/).

## Decision: adopted for development

| Adoption condition | Result |
|---|---|
| A1's largest deviation (point estimate) below v1 + P1's 0.29 | **met**: 0.26 (20-step returns, lag 3) |
| No Tier A pass becomes a failure | **met**: A2–A7 all pass; A7 is 99.32% |

The new development baseline is **v1 + P1 + P5**: κ = 0, dealers with θ = 0.811 and ρ = 0.136.

## Results

| | v1 + P1 | **v1 + P1 + P5 (κ = 0)** | κ = 0.0005 (sensitivity) |
|---|---|---|---|
| A1 largest deviation | −0.29 (20-step, lag 3) | **−0.26** (20-step, lag 3) | −0.29 (50-step, lag 1) |
| A2 (20-step momentum, $/day) | pass (−25.22) | pass (−26.60) | pass (−34.37) |
| A4 oracle; minus best public | +71.25; +62.93 | +90.65; +91.38 | +97.07; +95.65 |
| A7 two-sided | 99.51% | 99.32% | 99.38% |

A3, A5 and A6 pass in every column.

Lag-1 autocorrelation of q-step mid returns (B15):

| q (steps) | 1 | 2 | 5 | 10 | 20 | 50 | 100 |
|---|---|---|---|---|---|---|---|
| v1 + P1 | −0.23 | −0.26 | +0.04 | +0.24 | +0.25 | −0.26 | −0.39 |
| v1 + P1 + P5 | −0.24 | −0.27 | −0.02 | +0.18 | +0.23 | −0.23 | −0.30 |

Selected Tier B values (v1 + P1 → v1 + P1 + P5):
- **B1** kurtosis: 7.3 → 11.2 (wide intervals).
- **B3** \|r\| autocorrelation at lag 1: 0.15 → 0.17.
- **B6** sign memory at lag 10: 0.034 → 0.039.
- **B7** impact exponent: 0.92 → 0.89 at T = 25 and 0.93 → 0.81 (interval 0.69–0.95) at T = 100.
- **B9** share of a jump in the mid after 100 steps: 0.69 → 0.92. Jumps now persist, so the full
  share is 1.
- **B16** per day: market makers −1.80 → −49.80, noise traders −62.38 → −128.30, fundamental traders
  +119.99 → +189.27. The naive market-maker strategy no longer earns (+8.33 → −2.59).

## Pre-registered expectations against results

| Check | Expected | Result |
|---|---|---|
| A1 | lower largest deviation; the 50–100-step reversal shrinks towards zero | **partly**: lower (0.29 → 0.26); the reversal shrinks (100 steps: −0.39 → −0.30) but stays large |
| A1 at 10–20 steps | unchanged or higher | **no**: lower (0.24 → 0.18 at 10 steps) |
| A2 | uncertain | **pass** |
| A3, A5, A6, A7 | pass, unchanged | **yes** |
| A4 | oracle earns more | **yes**: +71.25 → +90.65 |
| B1 | kurtosis lower | **no**: 7.3 → 11.2 |
| B3 | unchanged | **yes** |
| B6 | unchanged or higher | **yes** |
| B7 | unchanged | **roughly**: slightly more concave at T = 100 |
| B9 | jumps fully persist | **yes**: 0.92 after 100 steps |

## What this shows

1. **Part of the reversal was inherited from the fundamental, but most of it is the market's own.**
   Removing intraday reversion of value takes 0.09 off the 100-step reversal and 0.03 off the 50-step
   one. What remains comes from trading: the overshoot after news (B9) and the decay of flow-driven
   deviations.
2. **With a value that persists, liquidity provision gets harder.** Market makers and noise traders
   lose more, and the naive market maker no longer earns. The fundamental traders, who know about
   value, earn more.
3. **Next, as fixed in the proposal,** the rejected mechanisms may be re-tested on the new baseline.
   P4 needs one change first: its Kalman prior must use the market's κ = 0. The current formula
   divides by zero at κ = 0 and needs the κ → 0 limit (prior variance v + δ·s²).
