# Proposal P2 · Institutions that split parent orders

Status: **rejected** (2026-10-27). It met three of the four adoption conditions, but A7 fell below
99% (98.79%). Results in [`results/p2-dev.md`](../../results/p2-dev.md). The `institution` type stays
in the engine, off unless listed.

Proposed 2026-10-27. Committed before any implementation or measurement, as required by
the change rules of the [validation protocol](../validation-protocol.md). Measured on top of P1
([`results/p1-dev.md`](../../results/p1-dev.md)): the baseline is v1 with P1's dealers.

## Mechanism

A new background trader type, `institution`. Each institution always works one parent order:
1. It draws a side at random, buy or sell with equal probability, independent of prices and of the
   fundamental. It draws a size L from a discrete Pareto distribution:
   P(L > x) = (x / L_min)^(−α), capped at L_max.
2. It executes the parent order as child orders of one share. At each step it sends one with
   probability `child_rate`. Each child is a protected market order (an immediate-or-cancel limit 20
   ticks through the reference price), as other background takers use.
3. When the parent order is complete it starts the next one at once. Shares left at the close are
   dropped.

Institutions do not look at the book, the price or the fundamental. They are liquidity traders: they
trade for reasons outside the market (flows, rebalancing) and pay for immediacy.

**Nothing else changes.** All other traders keep their v1 parameters, and P1's dealers keep their rule.
- **P1's parameters are re-fitted** in the new market with the same tool and method (bisection). P1
  defines θ and ρ as the dealers' rational response to the market they trade in. A market with
  institutions has different flow, so keeping the old values would make the dealers wrong by
  construction. This applies P1's own procedure. It is not a second mechanism.
- **The type is off unless listed** in the background specification, so the v1 market and the C6
  results are untouched.

## Why: the behaviour has independent support

- **Tóth, Palit, Lillo & Farmer (2015)** used member-level data from the London Stock Exchange. They
  found that the persistence of order signs, on time scales up to hours, is "overwhelmingly due to
  splitting rather than herding". The step-0 diagnostics found the opposite in v1, and P1 did not
  change it: at lag 10 the "same type, other trader" part dominates
  ([`results/diagnostics-v1.md`](../../results/diagnostics-v1.md)).
- **Lillo, Mike & Farmer (2005)** showed that splitting parent orders whose sizes have a power-law
  tail of exponent α gives order signs whose autocorrelation decays as a power law of exponent
  γ = α − 1. The relation was tested quantitatively on account-level Tokyo Stock Exchange data by
  Sato & Kanazawa (2023).
- **Liquidity traders.** Institutions that must trade and pay for immediacy are the economic reason
  liquidity provision can earn (Grossman & Miller 1988; the "who pays" question of the validation
  review). In v1 and P1 the money comes mainly from noise traders.

## Parameters and their source

| Parameter | Value | Source |
|---|---|---|
| α, tail exponent of parent sizes | 1.5 | Metaorder sizes have a tail exponent near 3/2 (Bershova & Rakhlin 2013; Sato & Kanazawa 2023). It gives γ = 0.5, inside the range Lillo & Farmer (2004) report for order signs (0.36–0.77). |
| L_min | 5 shares | Design choice: a few child orders, comparable with the background order sizes (1–5 shares) |
| L_max | 450 shares | Design choice: 10% of the v1 market's daily volume (4.54 shares per step × 1,000 steps), so that no parent order exceeds a tenth of the day's trading |
| `child_rate` | 0.25 per step | Design choice: one share every four steps, about 5.5% of market volume per active parent order |
| Number of institutions | 5 | Design choice: about 1.25 shares per step, roughly a fifth of the volume after they enter. Not calibrated; sensitivity below. |

None of these is chosen from Tier A or Tier B outputs.

## Control: same volume, no splitting

Institutions add volume, so a change could come from more uninformed trading rather than from
splitting. The control is identical, with one exception: each child order's side is drawn afresh,
independently. It has the same rate, sizes and counts, and no persistence. P1's parameters are
re-fitted for the control market too.

## Expected effects, written before measuring

Compared with the v1 + P1 development scorecard:

| Check | Expected (treatment) | Reasoning |
|---|---|---|
| B6 order-sign memory | **higher** at lags 10 and 100. The lag-10 split becomes **dominated by "same trader"**. The decay is slower, consistent with γ ≈ 0.5 over lags 10–1,000. | Child orders of one parent order share a side |
| B6, control | **lower** than the treatment; split unchanged from v1 + P1 | No persistence added |
| P1 re-fit | ρ **higher**; θ **lower** | More persistent flow; less information per share, since the added flow is uninformed |
| A1 predictable returns | **uncertain**: it may get worse | Dealers forecast only one step ahead. Long-memory flow they cannot anticipate moves their belief and drags the price along a metaorder, until fundamental and informed traders correct it. That is the trend Lillo & Farmer say real liquidity prevents. |
| A2 simple strategies | **uncertain**: momentum may earn again | Same reasoning |
| A3 round trip | still **loses** | |
| A4 room for skill | oracle earns **more** | Uninformed pressure creates mispricings |
| A5 response to orders | still passes | |
| A6 accounting, A7 two-sided book | unchanged | |
| B1 heavy tails | unchanged or slightly higher | |
| B3 volatility clustering | **higher** | Persistent activity |
| B7 impact exponent | **unchanged** | Book memory is unchanged |
| B9 news absorption | unchanged | |
| B16 who pays | institutions **lose**; market makers **earn more** than under P1 (−$1.80 per day) | Institutions pay for immediacy |

## Adoption rule for a mechanism aimed at Tier B

The protocol's rule addresses mechanisms aimed at a Tier A failure. P2 is aimed at B6 and at who
pays. Fixed here before measuring, P2 is adopted if all four hold:
1. in the treatment, the lag-10 sign-memory split is dominated by "same trader";
2. the treatment's sign memory at lag 100 exceeds the control's;
3. no Tier A pass becomes a failure;
4. A1's largest deviation does not grow by more than 0.05 (from 0.29).

Condition 4 is stricter than the protocol, because A1 already fails. Otherwise P2 is rejected,
whatever it does to Tier B.

## Measurement

1. Implement `institution` with the parameters above and a `shuffle_sides` option for the control.
   Extend `fit_flow_learning.py` to take a background and base market parameters.
2. Re-fit P1's θ and ρ in the treatment and in the control (200 days from 5,500,000).
3. Run `validate_market.py --dev` for treatment and control. Run a sign-memory decay fit (taker
   orders, lags 10–1,000) on the same days.
4. **Sensitivity:** 2 and 10 institutions, each with its own re-fit. Reported, not used to choose the
   number.
