# ABIDES RMSC04 Under the MarketClash Validation Protocol

The original ABIDES (`abides-jpmc-public` at `f9cbe51`) was run in its own environment, with its
standard background configuration `rmsc04.build_config`: defaults, 30-minute session, only the seed
varies. It was then scored with the statistics and strategy checks of the
[validation protocol](../doc/validation-protocol.md). Tools and setup are in
`codeclash/arenas/marketclash/tools/abides_reference/` (README there).
- Raw values: [`abides/rmsc04-score.json`](abides/rmsc04-score.json) (statistics) and
  [`abides/rmsc04-strategies-score.json`](abides/rmsc04-strategies-score.json) (strategies).
- Seeds: 200 sessions from 20,000,000, the same seeds for every strategy.

**Mapping.**
- The 30-minute session becomes 1,000 steps of 1.8 s.
- Cents play the role of ticks.
- The strategies are MarketClash's own (`tools/zoo.py`), trading as one extra ABIDES agent with the
  arena's limits (50 shares of position, 10 per order).
- Positions are marked at the closing fundamental.

ABIDES's market is a large-tick market: the median spread is 1 cent on a $1,000 price.

## Scorecard

| | Check | ABIDES RMSC04 | MarketClash v1 (block 0) | v1 + P1 + P5 (development) |
|---|---|---|---|---|
| A1 | Returns are not predictable | **fail**: +0.24 (90-s returns, lag 1; interval 0.21–0.28) | **fail**: +0.44 | **fail**: −0.26 |
| A2 | Simple public strategies do not earn | **fail**: three earn | **fail**: one earns | pass |
| A3 | Push and trade back does not earn | pass | pass | pass |
| A4 | Room for skill | pass: oracle +87.27, best public +7.45 | pass | pass |
| A5 | Price responds to orders | not measured | pass | pass |
| A6 | Accounting is sound | **fail**: self-trades on 107 of 200 days; cash and shares conserved | pass | pass |
| A7 | Two-sided book | pass: 99.16% | pass | pass |

For ABIDES, A4 compares the two strategies unpaired: an added agent changes ABIDES's latency model,
so a seed is not the same day across strategies. A5 needs paired runs with and without a metaorder,
which ABIDES does not provide for the same reason.

## A2: what earns in ABIDES

Mean daily PnL, with Bonferroni intervals over the eight A2 strategies (99.38%):

| Strategy | ABIDES ($/day) |
|---|---|
| **Book-imbalance taker** | **+7.45** (+5.90, +8.93) |
| **Momentum, 100-step window** | **+6.57** (+4.94, +8.18) |
| **Momentum, 50-step window** | **+3.61** (+1.92, +5.05) |
| Momentum, 20-step window | −1.51 |
| Momentum, 5-step window | −2.27 |
| Mean reversion to the opening price | −11.11 |
| Mean reversion to a moving average | −14.53 |
| Order-flow follower | −17.06 |

**Two free lunches.**
- **Momentum at 50–100 steps (90–180 s)** matches the positive return autocorrelation at those
  horizons (+0.24 and +0.20).
- **The book-imbalance taker** reads queue imbalance, which predicts the next price move in
  large-tick markets (Gould & Bonart 2016).

**Other strategies.**
- The market makers lose: naive −8.17, inventory-aware −7.31, starter bot −3.80.
- The contrarians lose, by $1.71–9.22 per day.
- Round trips lose $0.37–1.11 per day.

## Statistics

| | ABIDES RMSC04 | Reference |
|---|---|---|
| Lag-1 autocorrelation of q-step returns, q = 1 / 2 / 5 / 10 / 20 / 50 / 100 | −0.04 / −0.07 / −0.10 / −0.03 / +0.09 / **+0.24** / **+0.20** | |
| B1 excess kurtosis; tail index | 50.0; 2.05 (inconclusive) | > 0; 2–5 |
| B3 \|r\| autocorrelation, lags 1 / 5 / 10 | 0.21 / 0.00 / −0.03 (inconsistent at lag 10) | > 0 |
| B4 volume–\|r\| correlation | −0.03 (inconsistent) | > 0 |
| B6 order-sign memory, lags 1 / 10 / 100 | 0.067 / 0.037 / 0.002 | > 0 |
| B6 split at lag 10: same trader / same type, other trader | 0.005 / 0.040 (herding) | splitting |
| B10 spread | median 1 tick, 72% of steps at 1 tick | |
| B11 cancellations per trade | 1.30 | |
| B16 PnL per day: value / noise / market makers / momentum | +582 / −251 / −247 / −83 | |

The fundamental's own returns are uncorrelated at every horizon (all within ±0.02), so the
predictability comes from trading, not from the value process.

## What this shows

- **The standard configuration of the most widely used open-source simulator also gives away money
  to simple public strategies.** It fails three of the six Tier A checks measured here. Its own
  validation paper also reports that the absence of autocorrelation and the volume–volatility
  correlation were not reproduced. That agrees with A1 and B4 here.
- **Under this protocol, MarketClash's current development market (v1 + P1 + P5) fails only A1.** Its
  largest deviation (0.26) is similar in size to ABIDES's (0.24). The comparison depends on the time
  mapping, which sets which ABIDES horizons the step-based checks see, and on the different tick
  regimes. It is a comparison under a stated mapping, not a ranking of the two simulators.
- **Order-sign memory comes from herding in ABIDES too**, not from order splitting.
