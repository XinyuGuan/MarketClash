# Proposal P3 · Limit orders that replenish the side just consumed

Status: **rejected** (2026-10-27). A1 improved more than in the control, but A2 and A5 became failures.
Results in [`results/p3-p4-dev.md`](../../results/p3-p4-dev.md). The option stays in the engine, off by default.

Proposed 2026-10-27. Committed before any implementation or measurement, as required by
the change rules of the [validation protocol](../validation-protocol.md). The baseline is v1 + P1.
P2 was rejected, and the reason motivates this proposal ([`results/p2-dev.md`](../../results/p2-dev.md)):
the book thinned as liquidity demand grew, because liquidity supply does not respond to demand.
P3 targets Tier A failure A1.

## Mechanism

Noise traders supply most of the resting liquidity. Today each of their limit orders takes a random
side and a price uniform within ±20 ticks of the reference, so 43% of them trade on arrival. Under P3,
when the previous step's net taker flow is non-zero, a noise trader's limit order is, with
probability α, a **replenishing order**:
- it goes to the side the takers consumed: an ask after net buying, a bid after net selling;
- it is placed on the passive half of the same price distribution, 1 to 20 ticks from the reference,
  so that it rests.

Otherwise the order is drawn as in v1. The probability that a limit order lands on the ask after a
buy is then (1 + α)/2. This is the rule of the simplified model in Mastromatteo, Tóth & Bouchaud
(2014, section IV).

**Nothing else changes.**
- Noise traders' arrival rate, sizes, market-order share and cancellation are unchanged. The number
  of orders is unchanged; only the side and passivity of some limit orders change.
- **P1's θ and ρ are re-fitted** in the new market, as P1 itself requires.
- The option is off by default, so v1 and C6 are untouched.

## Why: the behaviour has independent support

- **Mastromatteo, Tóth & Bouchaud (2014)** show that when market orders attract an opposing flow of
  limit orders, persistent order flow can coexist with nearly diffusive prices, and metaorder impact
  becomes concave. Both are open problems in our market: A1, and B7 (impact exponent about 1).
- **The same compensation**, seen empirically, is how real markets reconcile long-memory order signs
  with unpredictable prices (Lillo & Farmer 2004; Bouchaud et al. 2004).
- **Economic reading.** When a side is consumed, the queue there is short and the price has moved
  towards resting interest. Liquidity providers refill it to earn the spread.

## Parameter

**α = 0.5, a design choice.** It is the middle of the range 0–1 studied in the model, and we have no
verified empirical estimate for our market. A sensitivity run at α = 0.25 and α = 1.0 is reported,
not used to choose α.

## Control: more passive liquidity, not conditioned on the flow

The treatment also turns some orders that would trade on arrival into resting orders. The control
therefore matches it exactly, with one exception: the replenishing order's side is random rather
than set by the last flow. It has the same probability α, the same placement and the same random
numbers. P1 is re-fitted for the control as well.

## Expected effects, written before measuring

Compared with the v1 + P1 development scorecard:

| Check | Expected (treatment) | Reasoning |
|---|---|---|
| A1 predictable returns | **lower** largest deviation; positive autocorrelation at 10–20 steps falls | Persistent flow meets refilled liquidity, so it moves the price less |
| A1, control | improves less than the treatment | More resting liquidity, but not where the flow goes |
| A2 simple strategies | still passes | |
| A3 round trip | still loses | |
| A4 room for skill | still passes | |
| A5 response to orders | still passes; impact smaller | |
| A6 accounting | unchanged | |
| A7 two-sided book | **higher** share of two-sided steps | The consumed side is refilled |
| B1 heavy tails | lower kurtosis | Fewer moves through an empty side |
| B3 volatility clustering | unchanged or lower | |
| B6 order-sign memory | unchanged | Takers are unchanged, apart from noise traders' limit orders that no longer trade on arrival |
| B7 impact exponent | **lower** (more concave) | Mastromatteo, Tóth & Bouchaud obtain concave impact from this rule |
| B9 news absorption | unchanged or slower | More liquidity to move through |
| B10 depth | higher near the best price | |
| B16 who pays | noise traders: uncertain | Replenishing orders earn the spread, but persistent flow can run over them |

Possible failures:
- overcorrection into reversal;
- a book so deep that prices stop absorbing news (B9);
- replenishing orders picked off (B12).

## Adoption rule

P3 is adopted if all three hold:
1. A1's largest deviation (point estimate) falls below the v1 + P1 value of 0.29;
2. it falls more than in the control;
3. no Tier A pass becomes a failure.

If 1 and 3 hold but not 2, neither variant is adopted. More passive liquidity would then explain the
change, and that would need its own proposal.

## Measurement

1. Implement the option (`replenish` = α, `replenish_random_side` for the control) with a unit test.
2. Re-fit P1 in the treatment, the control and the two sensitivity markets (200 days from 5,500,000).
3. Run `validate_market.py --dev` for each (200 days from 5,000,000).
