# Proposal P4 · Fundamental traders that learn the value and price it at the close

Status: **rejected again on the v1 + P1 + P5 baseline** (2026-10-28, addendum 1). A1's largest deviation stayed at
0.258 (0.258435 against the baseline's 0.257675). Results in [`results/p4-retest-dev.md`](../../results/p4-retest-dev.md).

First rejected 2026-10-27. Trends at 5–20 steps vanished, but the 50-step reversal deepened and A1's largest
deviation rose from 0.29 to 0.33. Results in [`results/p3-p4-dev.md`](../../results/p3-p4-dev.md). The option stays in
the engine, off by default.

Proposed 2026-10-27. Committed before any implementation or measurement, as required by
the change rules of the [validation protocol](../validation-protocol.md). The baseline is v1 + P1. P4
is tested separately from P3 against the same baseline. It targets Tier A failure A1 and the
diagnosis that v1's liquidity is not anchored on value ([`doc/background-models.md`](../background-models.md)).

## Mechanism

v1's five fundamental traders draw a fresh, very noisy estimate of the current fundamental
(standard deviation 30 ticks) at every decision, with no memory. Under P4 they estimate value the
way the value agents of ABIDES and the zero-intelligence agents of PyMarketSim do.

**1. They learn.** At each decision they observe the fundamental with the same noise as in v1 and
update a Kalman estimate r̂ under the fundamental's own mean-reverting model. This is the update of
ABIDES's `ValueAgent.updateEstimates`. After δ steps without an update:

    prior mean      r' = (1 − (1−κ)^δ)·r̄ + (1−κ)^δ·r̂
    prior variance  v' = (1−κ)^(2δ)·v + (1 − (1−κ)^(2δ)) / (1 − (1−κ)²) · s²
    update          r̂ = (σ_n² r' + v' o) / (σ_n² + v'),   v = σ_n² v' / (σ_n² + v')

Here o is the noisy observation, σ_n = 30 ticks, r̄ the daily mean and κ the reversion rate. The
per-step variance s² = σ² + p_jump·σ_jump² matches the variance of the fundamental's diffusion plus
its jumps.

**2. They value the asset at the close.** Positions are marked at the fundamental at the close, so the
relevant value is the expected closing value:

    r̂ + (r̄ − r̂)·(1 − (1−κ)^(T−t))

ABIDES value agents and PyMarketSim agents also estimate the value at the end of the period.

The daily mean r̄ is the opening reference price: the fundamental starts the day at its mean, and the
opening price is public. κ, σ and the jump parameters are those of the market's fundamental process,
which the traders are assumed to know, as in both simulators.

**Nothing else changes.** The trading rule is v1's, applied to the new valuation:
- if the best quote is mispriced by more than 6 ticks against the valuation, take it;
- otherwise rest a passive order at the valuation ± 6 ticks on a random side, replacing the previous
  one.

The rate, size and number of traders are unchanged. P1's θ and ρ are re-fitted. The option is off by
default.

## Why: the behaviour has independent support

- **Established designs.** In ABIDES and PyMarketSim, value-based traders hold Bayesian estimates of a
  mean-reverting value and of its closing level ([`background-models.md`](../background-models.md)).
  v1's fundamental traders are the only value-based liquidity in the market, but without memory
  their resting orders scatter about 30 ticks around value. That is why 63% of their limit orders
  trade on arrival.
- **Consistency with the payoff.** The settlement price is the closing fundamental. The validation
  review notes that an agent's relevant value is its expectation of the payoff, not today's latent
  state, which matters under mean reversion.

## Parameters

No new free parameter:
- σ_n = 30 is v1's observation noise;
- κ, σ, p_jump and σ_jump are the fundamental's defaults;
- r̄ is the opening reference.

Sensitivity: observation noise of 15 and 60 ticks (0.5× and 2×), reported and not used to choose.

## Ablation: learning without valuing at the close

The same traders, valuing at the current estimate r̂ instead of the closing value. This separates the
two parts of the estimation model. It is reported; the decision rests on the full P4.

## Expected effects, written before measuring

Compared with the v1 + P1 development scorecard:

| Check | Expected | Reasoning |
|---|---|---|
| A1 predictable returns | **lower** largest deviation | Resting liquidity sits at a stable valuation and pushes the price back towards it |
| A2 simple strategies | still passes | Mean reversion to the opening price could gain, because the closing valuation sits near the daily mean early in the day; risk noted |
| A3 round trip | still loses | |
| A4 room for skill | **lower**; it **could fail** | The oracle trades on today's fundamental, while the payoff is the closing one. If prices move towards the closing valuation, the oracle's information is worth less |
| A5 response to orders | still passes; impact more transient | |
| A6, A7 | unchanged | |
| B1 heavy tails | lower kurtosis | Prices move less after early jumps |
| B3 volatility clustering | lower | |
| B6 order-sign memory | unchanged | |
| B7 impact exponent | unchanged | |
| B9 news absorption | **a smaller share** of a jump reaches the mid | A jump moves the closing value by (1−κ)^(T−t) of its size, so a rational price moves less |
| B16 who pays | fundamental traders earn more; the informed trader earns less | The informed trader values at today's fundamental |

## Adoption rule

As in the protocol: A1's largest deviation (point estimate) falls below 0.29, and no Tier A pass
becomes a failure.

## Measurement

1. Implement `learn` and `value_at_close` options for `FundamentalTrader` with a unit test, and give
   the traders the number of steps in the day.
2. Re-fit P1 for P4, the ablation and the two sensitivity markets (200 days from 5,500,000).
3. Run `validate_market.py --dev` for each (200 days from 5,000,000).

## Addendum 1 · 2026-10-28 · re-test on the v1 + P1 + P5 baseline

Committed before any measurement on the new baseline, as P5 requires for re-tests
([`results/p5-dev.md`](../../results/p5-dev.md)).

**What changes.**
- **The baseline** is v1 + P1 + P5: a fundamental with κ = 0, and dealers re-fitted in it (θ 0.811,
  ρ 0.136).
- **The traders' model uses the market's κ = 0**, as this proposal already requires: their parameters
  are those of the market's fundamental. The Kalman prior's variance term
  (1 − (1−κ)^(2δ)) / (1 − (1−κ)²) is 0/0 at κ = 0. It is replaced by its limit δ, so the prior is a
  random walk: mean r̂ and variance v + δ·s². This fixes the code, not the model.
- **One variant instead of two.** With κ = 0 the expected closing value equals the current estimate,
  so P4 and its ablation coincide.

**What does not change.** The mechanism, σ_n = 30, the trading rule, the sensitivity runs at
observation noise 15 and 60, and the re-fit of P1 in each market.

**Adoption rule.** The protocol's rule with the new baseline's value:
1. A1's largest deviation (point estimate) falls below 0.26 (v1 + P1 + P5: 20-step returns, lag 3,
   −0.258);
2. no Tier A pass becomes a failure.

**Expected effects** against v1 + P1 + P5:
- the positive autocorrelation at 5–20 steps falls towards zero, as in the first test (10-step lag 1:
  0.24 → 0.02);
- the 50-step reversal is the open question. In the first test it deepened to −0.33, when part of it
  was inherited from the reverting fundamental, which P5 has removed;
- A4 still passes, but with a smaller margin, since prices absorb value faster;
- a jump reaches the mid more slowly than under P5 (B9). The learning traders weigh one noisy
  observation against their prior, rather than reacting to each one fully;
- everything else as in the original table.
