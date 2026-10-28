# Proposal P5 · A fundamental that does not revert within the day

Status: **adopted for development** (2026-10-28). A1's largest deviation fell from 0.29 to 0.26, and no Tier A
pass was lost. Results in [`results/p5-dev.md`](../../results/p5-dev.md).

Proposed 2026-10-28. Committed before any implementation or measurement, as required by
the change rules of the [validation protocol](../validation-protocol.md). The baseline is v1 + P1
([`results/p1-dev.md`](../../results/p1-dev.md)). P5 targets A1. In every variant tested so far
(P1–P4), a reversal at 50–100 steps has been the largest A1 deviation
([`results/p3-p4-dev.md`](../../results/p3-p4-dev.md)).

## Mechanism

The fundamental keeps its diffusion (2 ticks per step) and its jumps (probability 0.002 per step,
standard deviation 60 ticks). Its mean-reversion rate within the day changes from κ = 0.005 per step
(a half-life of about 140 of the day's 1,000 steps) to κ = 0. Within a day it is then a random walk
with jumps, a martingale.

Nothing else changes:
- the daily starting level is still drawn at random, so price levels cannot be memorised;
- all traders keep their v1 parameters;
- P1's θ and ρ are re-fitted in the new market, as P1 requires;
- `kappa` is already a market parameter (`market_params.fundamental.kappa`), so no code changes.

## Why: independent support

- **Economics.** The fundamental is the asset's payoff: positions are marked at the closing
  fundamental. A rational expectation of a payoff is a martingale (Samuelson 1965), and Kyle (1985)
  and Glosten & Milgrom (1985) model value that way. v1's value instead reverts within hours towards
  a mean that the opening price reveals, so part of the payoff is predictable from public
  information.
- **The validation review raised this before any of these results.** It asked what makes the hidden
  fundamental "economically fundamental": if settlement is at the close, the relevant value is the
  expected payoff, which matters under mean reversion.
- **The established simulator does the same.** ABIDES's oracle reverts with a half-life of about 48
  days, so within a session it is effectively a random walk (`doc/background-models.md`, verified
  in its source).
- **Diagnosis.** The fundamental's own returns have autocorrelation −0.13 at 50 steps and −0.18 at
  100 steps. In v1, faster reversion deepened the mid's 100-step reversal, and slower reversion
  reduced it ([`results/diagnostics-v1.md`](../../results/diagnostics-v1.md)).

## Parameter

κ = 0, which is the model described above, not a tuned value. There is no other new parameter. The
consequence is a more volatile day: the fundamental's standard deviation over a day becomes about 106
ticks (√(1,000 · 2² + 2 · 60²)), about 1% of the price. This is in the range of daily volatility for
individual stocks.

## Expected effects, written before measuring

Compared with the v1 + P1 development scorecard:

| Check | Expected | Reasoning |
|---|---|---|
| A1 predictable returns | **lower** largest deviation; the 50- and 100-step reversal shrinks towards zero | The inherited reversal disappears |
| A1 at 10–20 steps | unchanged or higher | Jumps are absorbed as before; the moves now persist, which may feed momentum traders |
| A2 simple strategies | **uncertain** | Persistent moves trigger background momentum traders more often; 20-step momentum may earn again |
| A3 round trip | still loses | |
| A4 room for skill | oracle earns **more** | Larger moves of value create larger mispricings |
| A5 response to orders | still passes | |
| A6, A7 | unchanged | |
| B1 heavy tails | kurtosis **lower** | Diffusion carries a larger share of the variance relative to jumps |
| B3 volatility clustering | unchanged | |
| B6 order-sign memory | unchanged or higher | More momentum trading |
| B7 impact exponent | unchanged | |
| B9 news absorption | jumps fully persist, so the mid's response is measured against 1.0 | |
| B15, fundamental's own profile | about zero at every horizon | By construction |

## Adoption rule

The protocol's rule: A1's largest deviation (point estimate) falls below v1 + P1's 0.29, and no
Tier A pass becomes a failure.

## Measurement

1. Re-fit P1 in the market with κ = 0 (200 days from 5,500,000).
2. Run `validate_market.py --dev` (200 days from 5,000,000).
3. **Sensitivity:** κ = 0.0005 (a half-life of about 1,400 steps, longer than the day). Reported, not
   used to choose.

**If P5 is adopted,** the rejected mechanisms P4, P2 and P3 may be re-tested on the new baseline,
each under its own adoption rule with the new baseline's values, and each with a short addendum
committed before it is measured.
