# P2 on Development Seeds: Institutions That Split Parent Orders

Results of proposal [P2](../doc/proposals/p2-order-splitting-institutions.md), measured as it specifies.
The baseline is v1 with P1's dealers ([`p1-dev.md`](p1-dev.md)).

| Run | Seeds | Tool |
|---|---|---|
| P1 re-fit in each market | 200 days from 5,500,000 | `tools/fit_flow_learning.py --background ... --market-params ...` |
| Scorecards | 200 days from 5,000,000 | `tools/validate_market.py --dev` |
| Sign-memory decay | 200 days from 5,000,000 | `tools/diagnose_market.py --sections signs,decay` |

Raw values: [`p2/`](p2/).

## Decision: rejected

| Adoption condition (fixed in the proposal) | Result |
|---|---|
| 1. The lag-10 sign split is dominated by "same trader" | **met**: same trader 0.025; other trader of the same type 0.011; different types −0.012 |
| 2. Lag-100 sign memory exceeds the control's | **met**: 0.008 (0.006, 0.010) against 0.002 (−0.000, 0.005) |
| 3. No Tier A pass becomes a failure | **not met**: A7 falls to 98.79% of steps two-sided, below the 99% bound (v1 + P1: 99.51%) |
| 4. A1's largest deviation grows by at most 0.05 | **met**: it falls, from −0.29 to −0.18 |

P2 as specified is rejected, and the development baseline stays v1 + P1. The miss is narrow, but the
rule does not depend on margins. Nothing here was re-run or re-parameterized to avoid it. The
sensitivity runs below show why: the book's thinning grows with the institutions' volume, and it
appears in the control too.

## Results

Each market has its own P1 re-fit (θ in ticks per share).

| | v1 + P1 | **5 institutions** | control (5, independent sides) | 2 institutions | 10 institutions |
|---|---|---|---|---|---|
| Re-fitted θ, ρ | 0.777, 0.130 | 0.631, 0.092 | 0.653, 0.077 | 0.749, 0.115 | 0.277, 0.065 |
| Institutions' share of taker orders | — | 34% | 34% | 17% | 52% |
| **A1** largest deviation | −0.29 (20-step, lag 3) | **−0.18** (50-step, lag 2) | −0.21 (50-step, lag 1) | −0.24 (50-step, lag 1) | −0.33 (10-step, lag 1) |
| A2 simple strategies | pass | pass | pass | pass | pass |
| A3 round trip | pass | pass | pass | pass | pass |
| A4 room for skill (oracle minus best public) | +62.93 | +20.72 | +27.70 | +46.56 | **−13.37, fail** |
| A5, A6 | pass | pass | pass | pass | pass |
| **A7** two-sided book | 99.51% | **98.79%, fail** | 99.06% | 99.27% | **97.52%, fail** |

Lag-1 autocorrelation of q-step mid returns (B15):

| q (steps) | 1 | 2 | 5 | 10 | 20 | 50 | 100 |
|---|---|---|---|---|---|---|---|
| v1 + P1 | −0.23 | −0.26 | +0.04 | +0.24 | +0.25 | −0.26 | −0.39 |
| 5 institutions | −0.29 | −0.32 | −0.14 | +0.05 | +0.14 | −0.17 | −0.30 |
| control | −0.29 | −0.33 | −0.14 | +0.03 | +0.15 | −0.21 | −0.31 |
| 10 institutions | −0.33 | −0.39 | −0.35 | −0.33 | −0.26 | −0.23 | −0.16 |

Order signs per taker order (B6 and the decay section):

| | v1 + P1 | 5 institutions | control |
|---|---|---|---|
| Lag 10 | 0.034 | 0.025 | 0.012 |
| Lag 100 | −0.005 | 0.008 | 0.002 |
| Lag-10 split: same trader / same type, other trader / different types | 0.013 / 0.027 / −0.005 | **0.025** / 0.011 / −0.012 | 0.005 / 0.011 / −0.003 |
| Power-law decay exponent, lags 10–1,000 (95% interval) | 0.80 (0.25, 1.30) | 0.85 (0.39, 1.35) | 0.73 (0.36, 1.19) |

Who pays whom, in dollars per day (B16):

| | v1 + P1 | 5 institutions | control | 10 institutions |
|---|---|---|---|---|
| Market makers | −1.80 | **+46.13** | +54.46 | +112.90 |
| Institutions | — | −88.66 | −42.13 | −152.55 |
| Noise traders | −62.38 | −35.93 | −28.81 | +3.67 |
| Fundamental traders | +119.99 | +126.20 | +68.79 | +61.43 |
| Momentum traders | −83.43 | −73.95 | −68.49 | −38.64 |

Other Tier B values for 5 institutions (v1 + P1 in brackets):
- B3 |r| autocorrelation at lag 1: 0.20 (0.15);
- B1 excess kurtosis: 14.4 (7.3);
- B7 impact exponent: 0.80 (0.92) at T = 25 and 0.92 (0.93) at T = 100;
- B9 share of a jump absorbed after 50 steps: 0.55 (0.74), gap half-life 43 (27) steps;
- median spread: 7 (6) ticks;
- market makers' realized spread at 50 steps: +1.04 (−1.33) ticks per share.

## Pre-registered expectations against results

| Check | Expected | Result |
|---|---|---|
| B6 | higher at lags 10 and 100; split dominated by same trader; decay consistent with 0.5 | **partly**: lag 10 lower (0.034 → 0.025); lag 100 higher (−0.005 → 0.008); split dominated by same trader; the decay exponent (0.85) has an interval that includes 0.5 but also the control's value, so it is not informative |
| B6, control | lower than treatment; split as in v1 + P1 | **yes** |
| P1 re-fit | ρ higher, θ lower | **θ yes** (0.78 → 0.63); **ρ no** (0.13 → 0.09): one-share child orders at random steps add little lag-1 correlation per step |
| A1 | uncertain, may get worse | **better**: −0.29 → −0.18 |
| A2 | uncertain | **pass**; momentum loses more |
| A3 | still loses | **yes** |
| A4 | oracle earns more | **no**: less (+71.25 → +42.16); the dealers' lower θ leaves less to correct |
| A5, A6 | pass, unchanged | **yes** |
| A7 | unchanged | **no**: 99.51% → 98.79% |
| B1 | unchanged or slightly higher | **higher**: 7.3 → 14.4, wide interval |
| B3 | higher | **yes**: 0.15 → 0.20 |
| B7 | unchanged | **roughly**: slightly more concave at T = 25 (0.80) |
| B9 | unchanged | **no**: slower absorption (0.74 → 0.55 after 50 steps) |
| B16 | institutions lose; market makers earn more | **yes**: −88.66 and +46.13 |

## What this shows

1. **Splitting does move the source of sign memory.** With institutions the lag-10 memory comes
   mostly from one trader continuing its own order, as in real markets (Tóth et al. 2015). With
   independent sides it does not.
2. **Adding liquidity demand thins the book, split or not.** A7 falls with the institutions' volume:
   99.27% with 2, 99.06% for the control, 98.79% with 5 and 97.52% with 10. Liquidity supply does not
   respond to demand: the dealers quote 5 shares every 5 steps whatever the flow, and the noise
   traders' orders do not depend on it. Liquidity that replenishes the side being consumed is the
   mechanism the validation review lists for exactly this situation (Mastromatteo, Tóth & Bouchaud
   2014).
3. **Uninformed demand gives liquidity provision an economic payer.** The dealers turn from −$1.80 to
   +$46.13 per day, and their realized spread turns positive.
4. **Much of the A1 improvement comes from volume, not from splitting.** The control improves A1
   almost as much (−0.21). More uninformed flow makes the re-fitted dealers learn less per share,
   which reduces their overshoot.

The next proposal is measured on top of v1 + P1. It is open whether it stays with the planned P3
(liquidity placed around value estimates) or turns to liquidity that replenishes the side being
consumed (point 2).
