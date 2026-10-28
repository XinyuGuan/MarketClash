# Step-0 Diagnostics of the v1 Market

Measurements only: the market model is unchanged. The purpose is to find what makes v1's returns
predictable (F1 in [`calibration.md`](calibration.md)) before any background trader is redesigned,
as the validation review recommends ([`doc/validation-review.md`](../doc/validation-review.md)).
Tool: `codeclash/arenas/marketclash/tools/diagnose_market.py`.

Data:
- 200 background-only development days from seed 5,000,000, never used for calibration (3,000,000) or
  validation (4,000,000);
- 200 days for each metaorder size and duration;
- each strategy of the exploitability zoo alone on the same 200 days.

Raw values: [`diagnostics-v1.json`](diagnostics-v1.json). On these days the 10-step mid-return
autocorrelation is 0.37, 0.32, 0.20 at lags 1–3 (validation days: 0.36, 0.31, 0.20).

## Summary

1. **News is absorbed slowly and then overshoots.** After a jump of the fundamental, the mid has
   moved 12% of the way after 10 steps and 71% after 50, then passes the fundamental. Return
   autocorrelation is 0.84 after jumps and 0.17 in quiet periods.
2. **Liquidity that follows the mid strengthens the trend.** With market makers that requote every
   step, the 10-step autocorrelation rises from 0.37 to 0.60; requoting every 10 steps lowers it to
   0.08.
3. **Momentum traders amplify the trend but do not set its horizon.** Without them the 10-step
   autocorrelation falls to 0.20. Changing their window from 20 to 10 or 40 steps leaves the peak at
   20-step returns.
4. **Order-sign memory comes from herding, not order splitting.** At lags of 10 and 100 trades, most of
   it comes from different traders of the same type trading in the same direction, mainly momentum
   and fundamental traders.
5. **Impact is linear and fully transient.** The impact exponent is about 1 at every duration. The move
   reverses within 100 steps, overshoots slightly, and has vanished after 300 steps.
6. **Only market making and 20-step momentum earn among public-information strategies.** An oracle
   that knows the fundamental earns +$62.55/day, about five times the best public strategy.

## 1. News absorption

204 jumps of at least 30 ticks. Mid and fundamental moves after the jump, as fractions of the jump:

| Steps after the jump | 0 | 5 | 10 | 20 | 50 | 100 | 200 |
|---|---|---|---|---|---|---|---|
| Mid | 0.01 | 0.07 | 0.12 | 0.26 | 0.71 | **0.86** | 0.34 |
| Fundamental | 1.00 | 0.97 | 0.94 | 0.89 | 0.79 | 0.62 | 0.33 |

The fundamental itself reverts towards its daily mean (OU, half-life about 140 steps). The mid
catches up with it after about 60 steps, is ahead of it at 100, and meets it again at 200.

Autocorrelation of 10-step returns:

| Pairs of bars | Pairs | Lag 1 | Lag 2 | Lag 3 |
|---|---|---|---|---|
| After a jump | 6,042 | **0.84** | 0.70 | 0.48 |
| Quiet | 13,288 | 0.17 | 0.15 | 0.07 |

- **After a jump:** a jump in the 200 steps before the end of the first bar.
- **Quiet:** no jump in the 200 steps before the end of the second bar.

Both rows use the overall mean and variance, so they are comparable with the unconditional values.

The gap between the mid and the fundamental has an RMS of 20.7 ticks. Its autocorrelation falls to
0.5 after 27 steps and is −0.23 at lag 100: the overshoot.

## 2. What shapes the trend horizon

Lag-1 autocorrelation of q-step mid returns. One setting is changed at a time; the same seeds are
used throughout.

| Market | q = 1 | 2 | 5 | 10 | 20 | 50 | 100 |
|---|---|---|---|---|---|---|---|
| **Default (v1)** | −0.17 | −0.10 | +0.16 | **+0.37** | **+0.44** | +0.13 | −0.28 |
| Momentum window 10 (default 20) | −0.20 | −0.14 | +0.11 | +0.28 | +0.36 | +0.20 | −0.15 |
| Momentum window 40 | −0.17 | −0.10 | +0.15 | +0.37 | +0.50 | +0.22 | −0.37 |
| No momentum traders | −0.21 | −0.17 | +0.02 | +0.20 | +0.31 | +0.26 | −0.03 |
| No fundamental traders | −0.11 | −0.05 | +0.28 | +0.51 | +0.64 | +0.66 | +0.54 |
| Market makers requote every step (default 5) | +0.21 | +0.35 | +0.53 | **+0.60** | +0.48 | −0.14 | −0.42 |
| Market makers requote every 10 steps | −0.20 | −0.19 | −0.09 | **+0.08** | +0.15 | −0.09 | −0.20 |
| Fundamental reverts twice as fast | −0.18 | −0.11 | +0.14 | +0.35 | +0.41 | +0.06 | −0.38 |
| Fundamental reverts half as fast | −0.18 | −0.11 | +0.17 | +0.40 | +0.48 | +0.18 | −0.23 |
| No fundamental jumps | −0.20 | −0.14 | +0.05 | +0.23 | +0.30 | −0.02 | −0.43 |
| *The fundamental's own returns (default)* | 0.00 | 0.00 | −0.01 | −0.02 | −0.04 | −0.13 | −0.18 |

- **The fundamental does not trend.** Its own returns are uncorrelated at short horizons, so the
  positive autocorrelation is produced by trading.
- **The long-horizon reversal is partly inherited.** The fundamental's mean reversion gives its own
  100-step returns −0.18, and faster reversion deepens the mid's reversal (−0.38). The overshoot adds
  the rest.
- **Jumps account for part of the trend, not all of it.** Without jumps the 10-step value falls from
  0.37 to 0.23.
- **Market-maker refresh speed is the strongest single lever.** Requoting every step makes the market
  makers re-center on each new mid and so carry every move forward. Slower refresh leaves quotes in
  place that absorb flow. That is a diagnostic, not a fix: stale quotes can be picked off.
- **Fundamental traders hold the price to value.** Without them, trends persist at every horizon.

## 3. Order signs

Trade-sign autocorrelation, counting each incoming order once. The three parts sum to the total.

| Lag (taker orders) | Total | Same trader | Same type, other trader | Different types |
|---|---|---|---|---|
| 1 | −0.011 | +0.004 | +0.014 | −0.029 |
| 10 | +0.029 | +0.008 | **+0.018** | +0.003 |
| 100 | +0.006 | +0.002 | **+0.006** | −0.001 |

Contributions at lag 10:

| Trader type | Same type, other trader | Same trader |
|---|---|---|
| Momentum | 0.011 | 0.005 |
| Fundamental | 0.009 | 0.002 |

Taker orders by type: noise 61%, fundamental 27%, momentum 9%, informed 2%, market makers 1%.

- **Without momentum traders,** the lag-10 total falls to 0.011; without fundamental traders, to
  0.019.
- **Counting fills instead of orders, as M1 did,** gives 0.19 at lag 1. That value is mechanical: one
  noise order that walks several resting orders produces several same-sign fills (same-trader part
  0.20). M1's pass rests on lags 10–100, where the two counts agree.
- **Interpretation.** In real markets, sign persistence comes mainly from one institution splitting a
  large order over time (Tóth et al. 2015). Such flow is unrelated to the price path, and liquidity
  providers can anticipate it. In v1 nobody splits orders. The persistence comes from traders of one
  type reacting to the same price or value signal, so it moves with the price. The passing M1 and the
  failing F1 have a common source.

## 4. Metaorder impact

A probe buys (or sells, on alternate days) Q shares in equal market orders over T steps from step 300.
Each day is compared with the same day without the probe. The market trades 4.54 shares per step, so
the probe's participation ranges from 2% (Q = 4, T = 200) to 113% (Q = 128, T = 25).

| Duration T | Exponent (95% CI) | Impact at completion, Q = 8 / 32 / 128 (ticks) | After 100 more steps, Q = 128 |
|---|---|---|---|
| 25 | 0.98 (0.90–1.10) | 2.7 / 11.1 / 32.1 | −3.1 (−4.8 to −1.2) |
| 50 | 1.13 (1.03–1.32) | 2.5 / 10.3 / 44.8 | −2.7 (−4.7 to −0.7) |
| 100 | 1.14 (0.92–1.59) | 1.9 / 6.7 / 34.1 | −4.8 (−6.5 to −3.2) |
| 200 | 0.99 (0.75–1.69) | 0.8 / 2.3 / 12.4 | −2.6 (−3.7 to −1.3) |

- **Impact is linear in size at every duration.** Longer executions move the price less, because the
  fundamental and informed traders push it back while the order is still running.
- **No impact is permanent.** Within 100 steps the price is slightly on the other side of the no-probe
  day. After 300 steps no cell differs from zero.
- **This is what latent-liquidity theory predicts for this book.** Concave impact needs metaorders
  shorter than the book's memory (Tóth et al. 2011; Bucci et al. 2019). v1's book renews within a few
  steps (section 5), shorter than every tested duration.
- **The reversion is a useful property.** An uninformed trader cannot move the price for long, so
  pushing the price does not pay.

## 5. Order lifecycle

| Trader type | Orders | Limit orders that trade on arrival | Resting orders: filled / cancelled / at close | Median life, filled / cancelled (steps) | Cancels per trade |
|---|---|---|---|---|---|
| Noise | 599,814 | 43% | 56% / 42% / 3% | 4 / 38 | 0.22 |
| Market makers | 160,000 | 3% | 48% / 52% / 0% | 2 / 5 | 0.14 |
| Fundamental | 199,369 | 63% | 63% / 37% / 0% | 1 / 2 | 0.06 |
| Momentum, informed | 52,905 | (immediate-or-cancel only) | — | — | 0 |

There are 0.42 cancellations per trade overall, matching M6.

**Nobody re-prices on new information:**
- market makers refresh on a timer;
- a noise trader cancels its oldest order only when it has five open;
- fundamental traders cancel and replace at each decision.

**Much of the "limit" flow is taking.** Noise traders place orders uniformly within ±20 ticks of the
mid on either side, so 43% of their limit orders cross the spread. The fundamental traders' estimates
have an error of 30 ticks, so 63% of theirs do. The resting book consists mostly of market-maker
quotes and the remaining noise orders.

**The carried-forward mid is not a measurement issue.** One side of the book is empty on 0.27% of
steps, and the spread exceeds 30 ticks (the reference price freezes) on 0.06%.

## 6. Exploitability zoo

Each strategy trades alone with the arena's limits; PnL is in dollars per day with a 95% CI.

| Strategy | PnL/day | Shares/day |
|---|---|---|
| No trading | 0.00 | 0 |
| Starter bot | +5.19 (+4.15, +6.15) | 223 |
| Naive market maker | **+13.17** (+11.29, +15.08) | 779 |
| Inventory-aware market maker | −4.97 (−8.05, −2.16) | 734 |
| Momentum, 5-step window | −0.74 (−1.13, −0.31) | 68 |
| **Momentum, 20-step window (baseline)** | **+6.30** (+4.11, +8.36) | 426 |
| Momentum, 50-step window | −4.71 (−7.19, −2.26) | 434 |
| Momentum, 100-step window | −24.16 (−26.62, −21.63) | 319 |
| Mean reversion to a moving average (baseline) | −15.85 (−17.29, −14.51) | 513 |
| Mean reversion to the opening price | −3.98 (−5.33, −2.60) | 455 |
| Book-imbalance taker | −56.88 (−58.94, −54.92) | 1,188 |
| Order-flow follower | −251.53 (−256.10, −246.92) | 2,997 |
| **Oracle (knows the fundamental)** | **+62.55** (+57.49, +67.77) | 786 |

- **Momentum with a 20-step window is the one public free lunch.** It matches the 20-step peak of
  section 2; shorter and longer windows lose.
- **Market making earns, and that has an economic source.** The money comes from the noise traders.
- **The opening price is not an exploitable anchor.** The fundamental starts each day at its daily
  mean, so the opening price reveals that mean. A strategy that reverts to it still loses.
- **The book-imbalance taker and the order-flow follower are naive.** They trade on every change of
  signal and lose mostly to the spread.
- **The oracle shows how much room there is to improve.** It takes only quotes mispriced by more than
  3 ticks. A first version that chased a target position with market orders lost $249/day.
- **In-process runs reproduce the evaluation tool within noise.** On evaluation days the in-process
  baselines gave:

  | Baseline | In-process | Evaluation tool |
  |---|---|---|
  | Momentum | +5.11 | +5.93 |
  | Naive market maker | +11.49 | +13.12 |
  | Mean reversion | −14.87 | −14.86 |
  | Starter bot | +4.78 | +4.88 |

  Exact equality is not expected, because the bot's name seeds its execution-order stream.

## Implications for the redesign

**Two levers set F1.** Both concern liquidity:
- how quickly information reaches the price;
- whether resting liquidity follows the mid.

Momentum traders are secondary. In the literature, prices absorb order-flow information because
market makers update on the unexpected part of the flow (Kyle 1985; Glosten & Milgrom 1985;
Madhavan, Richardson & Roomans 1997), and because liquidity is placed around value estimates. The
flow-following market maker of the calibration attempt reacted to all flow, including the predictable
part, and made the trend stronger.

**Order-sign memory should come from order splitting.** A trader that executes large parent orders
over time would supply it, with no tie to the price path.

**Concave impact needs liquidity that outlives the metaorders.** The full reversion of uninformed
impact is worth keeping.

**Candidate must-pass checks:**
- 20-step momentum no longer earns significantly;
- the oracle keeps a large margin over the best public strategy.
