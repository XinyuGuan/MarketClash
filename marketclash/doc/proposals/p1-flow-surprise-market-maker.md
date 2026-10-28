# Proposal P1 · Market makers that learn from surprises in order flow

Status: **adopted for development** (2026-10-27): θ = 0.777, ρ = 0.130. Results in
[`results/p1-dev.md`](../../results/p1-dev.md).

Proposed 2026-10-27. Committed before any implementation or measurement, as required
by step 1 of the change rules in the [validation protocol](../validation-protocol.md). Targets Tier A
failures A1 (predictable returns) and A2 (20-step momentum earns) of the
[v1 scorecard](../../results/scorecard-v1.md).

## Mechanism

Today each background market maker centres its quotes on the reference price, which is the current
mid (`MarketMaker` in `runtime/market/background.py`). Under P1 it centres them on its own belief
about value, μ:
- μ starts at the opening reference price;
- at every step, μ is revised by the unexpected part of the previous step's net taker flow:

      s_t = f_t − ρ · f_(t−1)        (f: shares bought by takers minus shares sold)
      μ  ← μ + θ · s_t

- the quotes are `round(μ) − round(skew · position) ± half_spread`, refreshed on the existing
  timer.

**Nothing else changes.** The half-spread (4), size (5), refresh interval (5 steps), inventory skew
(0.2), the number of market makers (2) and every other trader stay as they are. The mechanism is a
new option of `MarketMaker`, off by default, so the v1 market and the C6 results are untouched.

## Why: the behaviour has independent support

- **Glosten & Milgrom (1985), Kyle (1985).** A dealer who cannot tell informed from uninformed
  traders revises its value estimate by the information in the order flow. Competition then makes
  prices efficient. Returns become unpredictable because the dealer's belief is a martingale.
- **Madhavan, Richardson & Roomans (1997).** Order flow is autocorrelated, so only its unexpected
  part carries news. In their trade-indicator model the quote midpoint moves by θ times the
  surprise in the trade sign, with an AR(1) forecast of the next sign. P1 uses the same structure,
  with signed volume per step in place of signs.
- **Lillo & Farmer (2004); Bouchaud et al. (2004).** In real markets order signs are persistent, yet
  prices are nearly unpredictable, because liquidity compensates for the predictable part of the
  flow. Updating only on the surprise is the simplest form of that compensation.

The step-0 diagnostics ([`results/diagnostics-v1.md`](../../results/diagnostics-v1.md)) located v1's
trend in two places:
- quotes that follow the mid, which makes every move permanent and lets it carry on;
- information that reaches the price slowly.

P1 addresses both: the dealers stop re-centring on the mid, and they move their quotes as soon as
flow arrives.

## How P1 differs from the flow-following option already tried

The calibration attempt (entry 011) moved the quote centre by λ times an exponential average of
*all* recent flow, on top of the mid. The 10-step autocorrelation then stayed at 0.39–0.47 for every
λ. That option differed in three ways, each of which can create a trend:
1. it stayed anchored on the mid;
2. it reacted to the predictable part of the flow;
3. its average let a single burst of flow keep moving the quotes for a whole half-life.

P1 changes all three, as one mechanism taken from one published model. It is not a combination of
tweaks.

## Parameters and their source

The parameters are estimated from micro-level relations on development seeds (from 5,000,000), never
from Tier A or Tier B outputs:
- **ρ** is the lag-1 autocorrelation of per-step net taker flow, pooled within days.
- **θ** (ticks per share) is the least-squares slope of the dealer's pricing error before the update
  on the surprise:

      θ = Cov(F_t − μ_t, s_t) / Var(s_t)

  Here F_t is the fundamental and μ_t the belief before the update, which is the reference price in
  v1. This is the linear Bayesian update.

**Fixed point.** A rational dealer's θ is the slope in the market it is itself part of, and that
market changes once the dealers adopt the rule.
1. Estimate ρ and θ in v1.
2. Run the market with them and re-estimate both from the dealers' own beliefs.
3. Repeat until both change by less than 10%, at most five times.

Every iteration is reported. If it does not converge, that is a finding, and the last values are
used with a note.

A sensitivity run at 0.5× and 2× the final θ is reported. The value is not chosen from it.

## Expected effects, written before measuring

| Check | Expected | Reasoning |
|---|---|---|
| A1 predictable returns | **lower** at 10–20 steps; reaching the ±0.10 band is not expected for sure | Jumps reach the quotes through the first informed trades; the dealers stop carrying mid moves forward. Momentum traders still react to price moves. |
| A2 simple strategies | 20-step momentum earns **less** | Shorter trends |
| A3 round trip | still **loses** | Each leg moves the belief against the probe and pays the spread |
| A4 room for skill | oracle earns **less**, still passes | Smaller and shorter mispricings; the informed trader and the jumps remain |
| A5 response to orders | still passes; impact **more persistent** | Uninformed flow moves the belief until fundamental and informed traders correct it |
| A6 accounting | unchanged | |
| A7 two-sided book | unchanged | Same quoting rules and sizes |
| B1 heavy tails | 10-step kurtosis **higher or unchanged** | A jump is absorbed in fewer bars, so single bars move more |
| B3 volatility clustering | lag-1 \|r\| autocorrelation **lower** | Less of a jump's absorption spreads over neighbouring bars |
| B6 order-sign memory | **unchanged or lower** at lags 10–100 | The same traders trade; momentum traders may trigger less often |
| B7 impact exponent | **unchanged** (about 1) | Linear updating predicts linear impact |
| B9 news absorption | **faster**: more of a jump within 10 steps; shorter gap half-life | Dealers update on the informed flow at once |

Possible failures, to be reported if they occur:
- **The belief drifts away from the book.** The dealers then trade as takers on their own belief.
- **Feedback.** Large θ could create a loop: quotes move, which triggers momentum flow, which is
  another surprise.
- **Overcorrection** into negative autocorrelation.
- **The dealers lose money** to adverse selection (B12, B16).

## Amendment 1 · 2026-10-27 · before any Tier A or Tier B measurement

**What happened.** The fixed-point iteration above was run on 200 development days from 5,500,000
(`tools/fit_flow_learning.py --method iterate`). It did not converge. It oscillated with growing
amplitude:

| Run | θ used | θ estimated | ρ estimated | Dealers' RMS error (ticks) |
|---|---|---|---|---|
| v1 | — | 1.158 | 0.092 | 19.4 |
| 1 | 1.158 | 0.373 | 0.165 | 87.2 |
| 2 | 0.373 | 1.147 | 0.078 | 20.2 |
| 3 | 1.147 | 0.208 | 0.158 | 98.8 |
| 4 | 0.208 | 1.343 | 0.069 | 22.5 |
| 5 | 1.343 | −0.231 | 0.160 | 139.6 |

**Why.** With a large θ, the dealers' belief follows the uninformed noise flow and drifts far from
value (an RMS error near 100 ticks). In such a market the slope is small. With a small θ the belief
stays near value and the slope is large. The estimated slope therefore falls steeply as θ rises.
Plain iteration of such a map overshoots the fixed point and diverges (a cobweb).

**The literal fallback is not meaningful.** The rule above says to use the last values, but the last
θ is negative: dealers would move their quotes against the flow.

**Amendment.** The estimand is unchanged: the fixed point θ* at which the slope estimated in the
market that uses θ* equals θ*. Only the method changes, to bisection (`--method bisect`, now the
default):
- the bracket runs from θ = 0.05 (dealers that barely learn) to the v1 estimate;
- at each θ, ρ is re-estimated until it changes by less than 10%;
- the bracket is halved until its width is below 10% of its midpoint.

**Restrictions.**
- Neither the amendment nor its outcome uses any Tier A or Tier B quantity. The only results seen so
  far are the fits in the table.
- If no bracket exists, or the solution leaves the dealers' RMS error far above v1's, that is
  reported as a finding. θ is not adjusted to avoid it.

## Measurement and adoption

1. Estimate ρ and θ (fixed point above) on development seeds.
2. Run `validate_market.py --dev` for v1 and for v1 + P1. Run `diagnose_market.py` for the horizon
   profile and the news absorption.
3. **Adopt P1** if it improves A1 or A2 and no Tier A pass becomes a failure. Tier B side effects are
   reported either way.
4. **If P1 does not improve A1 or A2,** the hypothesis that dealer learning is the missing piece is
   rejected for this form. P2 (order splitting) and P3 (value-based liquidity) are then tested
   against the same baseline.
