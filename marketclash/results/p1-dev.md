# P1 on Development Seeds: Market Makers That Learn From Order-Flow Surprises

Results of proposal [P1](../doc/proposals/p1-flow-surprise-market-maker.md), measured as it specifies.
All runs use development seeds, and the validation blocks are untouched.

| Run | Seeds | Tool |
|---|---|---|
| Parameter fit | 200 days from 5,500,000 | `tools/fit_flow_learning.py` |
| Scorecards | 200 days from 5,000,000 | `tools/validate_market.py --dev` |
| Contrarian check | 200 days from 5,000,000 | `validate_market.strategy_day` |

Raw values: [`p1/`](p1/).

## Parameters

| | ρ | θ (ticks per share) | Dealers' RMS pricing error (ticks) |
|---|---|---|---|
| Estimated in v1 (dealers quote around the mid) | 0.092 | 1.158 | 19.4 |
| Fixed point, by bisection (amendment 1) | **0.130** | **0.777** | 29.5 |

**The proposal's plain iteration oscillated and diverged.** After five runs it ended at θ = −0.23
([`p1/fit-iterate.json`](p1/fit-iterate.json)). The reason is the steep fall of the estimated slope
as θ rises: at θ near 1.2 the dealers follow the uninformed noise flow, their belief drifts about 100
ticks from value, and the slope estimated there is small. Amendment 1, committed before any Tier A or
Tier B measurement, finds the same fixed point by bisection ([`p1/fit-bisect.json`](p1/fit-bisect.json)).

**At the fixed point the dealers' belief is 50% further from value than v1's mid** (29.5 against 19.4
ticks). The proposal's amendment asks for this to be reported rather than avoided.

## Scorecards

Sensitivity runs use 0.5× and 2× θ, with the same ρ. They are reported, not used to choose θ.

| | v1 | **v1 + P1** | P1, θ × 0.5 | P1, θ × 2 |
|---|---|---|---|---|
| **A1** predictable returns | fail | fail | fail | fail |
| — furthest from zero (95% interval) | +0.44 (0.42, 0.47), 20-step lag 1 | **−0.29** (−0.31, −0.27), 20-step lag 3 | +0.19 (0.11, 0.27), 20-step lag 1 | −0.34 (−0.39, −0.29), 50-step lag 1 |
| **A2** simple strategies | fail: 20-step momentum +6.30 | **pass** | pass | fail: mean reversion +34.24 and +41.31 |
| A3 round trip | pass | pass | pass | pass |
| A4 room for skill (oracle; minus best public) | +62.55; +49.37 | +71.25; +62.93 | +32.91; +17.14 | +198.14; +156.83 |
| A5 response to orders | pass | pass | pass | pass |
| A6 accounting | pass | pass | pass | pass |
| A7 two-sided book | 99.73% | 99.51% | 99.61% | **98.86%, fail** |

Lag-1 autocorrelation of q-step mid returns (B15):

| q (steps) | 1 | 2 | 5 | 10 | 20 | 50 | 100 |
|---|---|---|---|---|---|---|---|
| v1 | −0.18 | −0.11 | +0.16 | +0.37 | +0.44 | +0.13 | −0.28 |
| **v1 + P1** | −0.23 | −0.26 | +0.04 | +0.24 | +0.25 | **−0.26** | −0.39 |
| P1, θ × 0.5 | −0.26 | −0.30 | −0.13 | +0.01 | +0.19 | +0.03 | −0.07 |
| P1, θ × 2 | −0.33 | −0.33 | −0.17 | −0.09 | −0.08 | −0.34 | −0.43 |

Selected Tier B values, the rest in the JSON files:

| | v1 | v1 + P1 | θ × 0.5 | θ × 2 |
|---|---|---|---|---|
| B9 share of a jump in the mid after 10 / 50 / 100 steps (fundamental: 0.94 / 0.79 / 0.62) | 0.12 / 0.71 / 0.86 | 0.15 / 0.74 / 0.69 | 0.11 / 0.48 / 0.58 | 0.24 / 0.51 / 0.50 |
| B9 mid–fundamental gap: half-life (steps), RMS (ticks) | 27, 20.7 | 27, 25.3 | 31, 19.5 | 53, 106.0 |
| B10 median spread (ticks) | 5 | 6 | 6 | 8 |
| B12 market makers' realized spread at 50 steps (ticks/share) | −0.35 | −1.33 | +1.31 | −15.14 |
| B16 market makers' PnL per day ($) | +6.22 | −1.80 | +63.35 | −662.25 |
| B16 fundamental traders' PnL per day ($) | +76.31 | +119.99 | +6.82 | +987.71 |
| B3 \|r\| autocorrelation, lag 1 | 0.25 | 0.15 | 0.24 | 0.11 |
| B7 impact exponent, T = 25 / 100 | 0.98 / 1.14 | 0.92 / 0.93 | 0.92 / 1.13 | 1.03 / 0.67 |

## Is the new reversal exploitable?

Under P1, 50-step returns reverse: −0.26 at lag 1. Protocol 1.0's A2 list has momentum at four
horizons but mean reversion only at slow horizons. We therefore ran contrarian strategies (the
momentum baseline with its target reversed), as a diagnostic outside A2. Mean PnL per day, 95%
interval:

| Window | v1 | v1 + P1 | P1, θ × 0.5 |
|---|---|---|---|
| 10 steps | −18.69 (−20.73, −16.67) | −36.94 (−38.81, −35.15) | −5.25 (−5.89, −4.65) |
| 20 steps | −35.02 (−37.46, −32.33) | −50.00 (−52.25, −47.70) | −16.84 (−18.02, −15.66) |
| 50 steps | −33.28 (−35.33, −31.17) | −28.18 (−30.02, −26.33) | −25.49 (−26.80, −24.14) |

All lose. Spread and impact cost more than the reversal pays. At 2× θ the reversal is large enough
that the A2 mean-reversion strategies earn $34–41 per day.

## Pre-registered expectations against results

| Check | Expected | Result |
|---|---|---|
| A1 | lower at 10–20 steps | **yes**: 0.37 → 0.24 and 0.44 → 0.25 (a reversal appears at 50 steps) |
| A2 | 20-step momentum earns less | **yes**: +6.30 → −25.22 |
| A3 | still loses | **yes** |
| A4 | oracle earns less, still passes | **no**: it earns more (+71.25), because mispricings are larger; passes |
| A5 | passes; impact more persistent | **yes** at T = 100 (+0.07 remaining after 100 steps, against −0.14); about zero at T = 25 |
| A6, A7 | unchanged | **yes** |
| B1 | kurtosis higher or unchanged | **yes**: 7.03 → 7.31 |
| B3 | lag-1 \|r\| autocorrelation lower | **yes**: 0.25 → 0.15 |
| B6 | unchanged or lower at lags 10–100 | **mixed**: 0.029 → 0.034 at lag 10, 0.006 → −0.005 at lag 100 |
| B7 | unchanged | **yes**: about 0.9–1 |
| B9 | more of a jump within 10 steps; shorter gap half-life | **partly**: 0.12 → 0.15; half-life unchanged (27) |

Failure modes named in the proposal that occurred:
- overcorrection into negative autocorrelation;
- dealers losing money (−$1.80 per day);
- at 2× θ, feedback that breaks the market (A2 and A7 fail).

## Decision

**The adoption rule is met.**
- A2 turns from fail to pass.
- A1 still fails, but its largest deviation falls from 0.44 to 0.29.
- No Tier A pass becomes a failure.

P1 at the fixed point (θ = 0.777, ρ = 0.130) is therefore adopted for development. P2 and P3 are
measured on top of it.

Three findings constrain what comes next:
1. **The fitted θ sits close to an unstable regime.** At 2× θ the market breaks; at 0.5× θ returns
   are nearly unpredictable from 10 steps on and dealers earn. The micro-level fixed point does not
   coincide with the most efficient setting. One explanation, not tested: the AR(1) forecast misses
   the longer memory of herding flow (B6), so dealers treat predictable flow as news and overreact.
2. **The dealers lose money at the fixed point.** Their spread was held at v1's 4 ticks by design. In
   Glosten–Milgrom the spread is what covers adverse selection.
3. **Order-sign memory still comes from herding** (B6 split at lag 10: same trader 0.013, other trader
   of the same type 0.027). P2, a trader that splits parent orders, addresses this source directly.
