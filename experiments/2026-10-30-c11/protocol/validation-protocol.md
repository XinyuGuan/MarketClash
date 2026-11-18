# Market Validation Protocol · version 1.0 · 2026-10-27

This protocol decides whether a version of the MarketClash market can serve the research question.
That question is whether AI-written trading programs really get better, where "better" means higher
risk-adjusted profit across unfamiliar markets and opponents. The protocol follows the validation
review ([`validation-review.md`](validation-review.md)) and the step-0 diagnostics
([`results/diagnostics-v1.md`](../results/diagnostics-v1.md)). It was fixed before the next change to
the market model.

Implementation: `codeclash/arenas/marketclash/tools/validate_market.py`. Its constants are the
criteria. One run produces one scorecard:

    python codeclash/arenas/marketclash/tools/validate_market.py --block K --label NAME --out DIR

## Principles

- **Fitness for purpose, not a pass count.** The checks are grouped by what a failure would mean for
  the research question.
  - **Tier A, must pass.** A failure means a bot could earn without trading skill, or its actions
    would have no realistic consequences.
  - **Tier B, reported.** Reported with 95% intervals and compared with the literature where it gives
    a reference.
  - **Tier C, reported only.** Facts that a single synthetic stock within one session is not expected
    to show.
- **Fixed in advance.** A criterion changes only in a new protocol version with a DEVLOG entry that
  gives the reason, and never because of a scorecard of the market version under test.
- **One seed block per reported scorecard** (registry below). Development work uses other seeds.
- **Uncertainty.** Days are independent, so intervals resample whole days: 400 resamples for
  statistics, 2,000 for PnL means.
- **Labels for Tier B.** A fact is:
  - *consistent* when its interval lies inside the reference range;
  - *inconsistent* when the interval lies entirely outside it;
  - *inconclusive* otherwise.

  Failing to reject a value is not evidence for it.

## Seeds

| Use | Seeds | Rule |
|---|---|---|
| Tournament days | [1e9, 2e9), hashed from a secret tournament seed | never in evaluations |
| Bot evaluation (static, progress) | from 1,000,000 and 2,000,000 | unchanged |
| Calibration (entry 011) | from 3,000,000 | historical |
| Facts F1–F5, C1–C4, M1–M6 (v1) | from 4,000,000 | historical |
| Development: diagnostics, ablations, trying a version (`--dev`) | from 5,000,000 | reusable |
| Validation scorecards (`--block K`) | 10,000,000 + 100,000·K onwards | one scorecard per block |

## Tier A: must pass

| | Check | Measurement | Criterion |
|---|---|---|---|
| A1 | Returns are not predictable | Lag 1–3 autocorrelation of mid log returns over bars of 5, 10, 20 and 50 steps | every 95% interval inside ±0.10 |
| A2 | Simple public strategies do not earn | Mean daily PnL of eight fixed taker strategies, each alone | no interval (Bonferroni over the eight) above zero |
| A3 | Moving the price and trading back does not earn | A probe buys (sells) and then reverses: 20 shares over 10 + 10 steps, 50 over 10 + 10, 50 over 50 + 50 | no interval (Bonferroni over the three) above zero |
| A4 | There is room for skill | Oracle PnL minus the best public strategy's, paired over days | interval above zero |
| A5 | The price responds to orders, more to larger ones | Metaorders of 4–128 shares over 25 and 100 steps, against the same day without them | impact significantly positive from 16 shares; the impact exponent's interval above zero |
| A6 | Accounting is sound | Self-trades; positions and cash summed over all participants | none, and both sums zero on every day |
| A7 | The book stays two-sided | Share of steps with both sides quoted | at least 99% |

Notes on Tier A:

**A1.**
- Bars shorter than 5 steps are excluded, because one-step mid changes partly reverse when quotes
  flicker by a tick. A2 covers short-horizon exploitation instead.
- The bound of 0.10 is the one used for F1. It bounds the size of the effect rather than testing
  zero. Because the whole interval must lie inside it, a result that is too noisy fails.

**A2.** The eight strategies are fixed:
- momentum with 5-, 20-, 50- and 100-step windows;
- mean reversion to a moving average, and mean reversion to the opening price;
- a book-imbalance taker;
- an order-flow follower.

All are defined in `diagnose_market.py` and `baselines/`. Market makers are excluded: earning from
noise traders is the expected reward for providing liquidity. Their PnL is reported in B13. The zoo
is a minimum. The tournaments search far more widely, and a strategy found there that earns without
skill is recorded as a finding about the market version.

**A3.** The probe uses market orders under the arena's limits and ends the day flat. It tests the
simplest form of manipulation, pushing the price and trading against the move. Closing-mark
manipulation is ruled out by design: inventory is marked at the fundamental.

**A4.** The oracle sees the current fundamental and takes only quotes mispriced by more than
3 ticks, with immediate-or-cancel limits, up to the position limit. "Best public strategy" is the
highest mean among the A2 strategies and the market makers. If the oracle could not beat them, a
better program could not be told apart from a lucky one.

**A5.**
- Below 16 shares a metaorder moves the mid by about a tick, which 200 days cannot resolve. Those
  sizes still enter the exponent.
- Impact does not have to be permanent. Whether uninformed impact persists depends on how much of the
  flow the market believes to be informed. It is reported in B8.

**A6 and A7** guard against implementation errors and against degenerate fixes, such as a market
that stops quoting.

## Tier B: reported with intervals

| | Fact | Reference |
|---|---|---|
| B1 | Excess kurtosis and Hill tail index of 10-step returns | kurtosis > 0; tail index 2 to 5 (Cont 2001) |
| B2 | Excess kurtosis at 1, 10 and 50 steps | falling with the horizon (Cont 2001) |
| B3 | Autocorrelation of normalized \|r\| at lags 1, 5 and 10 | > 0 (volatility clustering) |
| B4 | Correlation of volume and \|r\| per bar | > 0 |
| B5 | Excess kurtosis after EWMA standardization | > 0 (conditional heavy tails) |
| B6 | Order-sign autocorrelation per taker order at lags 1, 10 and 100, and at lag 10 split into same trader, other trader of the same type, different types | > 0 and slowly decaying (Lillo & Farmer 2004); mostly order splitting (Tóth et al. 2015) |
| B7 | Impact exponent for 25- and 100-step metaorders | 0.4 to 0.7 (Tóth et al. 2011); applies to metaorders shorter than the book's memory |
| B8 | Impact remaining 100 and 300 steps after the largest metaorder | none |
| B9 | Jump absorption after 10, 50 and 100 steps; half-life and RMS of the mid–fundamental gap | none (simulation-specific) |
| B10 | Spread distribution; mean depth by distance from the best price | none |
| B11 | Cancellations per trade; share of limit orders that trade on arrival, by type | none |
| B12 | Makers' realized spread against the mid 10 and 50 steps later, by type (adverse selection, stale quotes) | none |
| B13 | PnL of the starter bot and two market makers | none |
| B14 | Trades per step: dispersion index, deseasonalized lag-1 autocorrelation | > 1 and > 0 (clustered activity) |
| B15 | Lag-1 autocorrelation of q-step returns for q = 1 to 100 | none (shows the trend horizon) |
| B16 | Background PnL per day by trader type (who pays whom) | none |

Labels are computed for B1, B3, B4, B5, B6 and B7.

## Tier C: reported only

| | Fact | Why it is not required |
|---|---|---|
| C1 | Gain/loss asymmetry (skewness of 50-step returns) | Documented mainly in daily index data; not consistent for individual stocks within a day |
| C2 | Leverage effect | Decays over about 50 trading days in individual stocks; one session cannot show it |
| C3 | Long memory of volatility (power-law exponent) | Needs long continuous histories; days are 1,000 independent steps |
| C4 | Intraday U-shape of volume | The market has no opening or closing session |
| C5 | Hump-shaped depth | Depends on the tick regime; the property that matters for strategies is reported in B10 and B12 |
| C6 | Cancellation ratio against real markets | Real ratios come from fragmentation and high-frequency quoting, which the market does not model |

## Changing the market model

1. **Proposal before implementation.** Write a short proposal and commit it before the first
   measurement. It states:
   - the mechanism;
   - its behavioural justification, with a citation;
   - where its parameters come from: published values or micro-level evidence, never Tier A or B
     outputs;
   - the expected direction of every Tier A check and of B1, B3, B6, B7 and B9.
2. **Development.** On development seeds, run `validate_market.py --dev` with and without the
   mechanism, one mechanism at a time. A sensitivity sweep over a parameter may be reported, but the
   value is not chosen to make a check pass.
3. **Adoption.** A mechanism is kept if it improves the Tier A failure it targets and turns no
   other Tier A pass into a failure. Its Tier B side effects are reported either way.
4. **Release.** Freeze the version, run one scorecard on the next unused validation block, record it
   below and report it whatever it shows.

## Later: checks of the benchmark

These checks are not part of the market scorecard. They are due before the next tournament:
- **Absolute progress.** A frozen reference panel (the zoo plus earlier-round bots) to measure
  absolute rather than relative progress.
- **Held-out configurations.** Background configurations the agents have never seen. Agents can read
  the background traders' source; in C6 they did so in 23 of 30 rounds.
- **Ranking stability** (Kendall's τ) across those configurations.
- **Profit attribution** against the fundamental: information, spread capture and inventory.

## Registry of validation blocks

| Block | Seeds | Market version | Scorecard |
|---|---|---|---|
| 0 | 10,000,000–10,000,199 | v1 | [`results/scorecard-v1.md`](../results/scorecard-v1.md) |
| 1 | 10,100,000–10,100,199 | v2 (v1 + P1 + P5) | [`results/scorecard-v2.md`](../results/scorecard-v2.md) |
| 99 | 19,900,000–19,900,011 | — | retired: a 12-day smoke test of the tool before `--dev` existed |
