# v1 Checkpoint: Meaningful Competition

John's advice on the proposal was to get a basic version of the arena running as soon as possible and
then make sure the agents can compete in a meaningful manner. v0 runs end to end; this checklist turns
"meaningful" into criteria that can be tested. v1 is reached when every item passes. The criteria
follow Report B of the [engine survey](engine-survey.md), adapted to the v0 code.

## Evaluation protocol

- **Seeds.** Each tournament round's day seeds are hashed from a tournament seed that agents never
  see, and lie in [10⁹, 2·10⁹). Seeds of past rounds therefore do not reveal later rounds, and during
  a round a bot cannot learn the day's seed (DEVLOG 008). Evaluation uses base seeds from 1,000,000
  upward, so evaluation days never appear in tournament logs.
- **Scenario.** v0 defaults unless stated: 1,000 steps per day, background
  `noise=10,mm=2,momentum=3,fundamental=5,informed=1`, inventory marked at the closing fundamental.
- **Paired comparisons.** Every bot in a comparison trades the same days (common random numbers), and
  differences are computed day by day.
- **Uncertainty.** 95% confidence intervals from a percentile bootstrap over days.
- **Reference bots** live outside the agent workspace, so agents do not receive strong strategies
  for free.

## Criteria

Latest results: [`results/checkpoint.md`](../results/checkpoint.md), interpreted in DEVLOG entry 007.

| # | Criterion | Test | Status |
|---|---|---|---|
| C0 | Accounting closes | Cash and positions over all participants sum to zero, so PnL is zero-sum under any mark | Pass (unit test) |
| C1 | Determinism | Same seed and bots give byte-identical logs, independent of agent order | Pass (unit test) |
| C2 | Bots interact | A bot's PnL changes significantly when a competitor joins the same market | Pass |
| C3 | Strategies separate | Substantively different reference strategies get significantly different scores, for reasons we can explain; the ranking holds on a second, disjoint seed set | Pass; some explanations are still hypotheses |
| C4 | Noise floor and round length | Two copies of one bot show no significant difference (no seat or name advantage); `sims_per_round` is chosen so that the smallest detectable difference is below the gaps in C3 | Pass; use 50 days per round |
| C5 | No cheap exploits | (a) Order spam earns nothing. (b) Marking the close does not pay under the default mark. (c) At runtime a bot cannot read hidden state or other bots' code | (a), (b) pass; (c) pass, verified with probe bots in the container (DEVLOG 008) |
| C6 | Real agents compete | A tournament with at least two real models: code changes every round, score changes exceed the noise floor, and agents use the logs | Pass: DeepSeek V4 Flash vs V4.1 Flash, 15 rounds ([results](../results/c6-deepseek-flash.md), DEVLOG 009) |

### C2 · Bots interact

If bots never affect each other, the "competition" is several independent backtests. The test adds a
competing market maker to a market that already contains one, and measures the change in the first
bot's daily PnL on the same days. Pass: the 95% CI of the paired change excludes zero.

### C3 · Strategies separate

Reference strategies: no trading, the starter bot, a naive symmetric market maker, an inventory-aware
market maker, a momentum taker and a mean-reversion trader. Each trades alone against the background
(static view) and all trade together (competitive view). Pass: the no-trade bot scores exactly zero;
at least one strategy is reliably profitable; the main pairwise differences have CIs that exclude
zero; and the order is the same on a second seed set. The inventory-aware market maker beating the
naive one is expected only where inventory risk matters, so a different result calls for an
explanation, not for retuning the market until it holds.

### C4 · Noise floor and round length

The v0 smoke tests showed identical bots several dollars apart over three short days. Two copies of
the starter bot trade the same days under different names. Pass: their paired difference has a CI
containing zero. From the per-day standard deviation of such differences, choose the number of days
per round so that the smallest detectable difference is below the gaps that matter in C3.

Decision (2026-10-27): tournaments use **50 days per round**. Adjacent reference strategies need
16–49 days to be told apart, and a $1 difference between otherwise identical bots needs about 27.

### C5 · No cheap exploits

- (a) A bot that sends the maximum number of orders every step is held back by the order limits and
  does not earn a positive score.
- (b) A bot that buys aggressively in the last steps of the day to lift the closing price gains
  nothing when inventory is marked at the fundamental value, and does gain when it is marked at the
  last trade (which shows the switch works).
- (c) Each bot runs in its own process as its own unprivileged user, with a private directory; the
  fundamental value only exists in the runner's memory, and the day's seed (which would let a bot
  replay the day with the simulator) is kept from bots: hashed across rounds, passed through a
  root-only file, logs root-only during play, and a hashed RNG seed for the bots. Probe bots in the
  container confirmed that a bot cannot read the seed, the logs, another bot's code or another
  process's environment, and cannot signal the runner or another bot.

### C6 · Real agents compete

Run a short tournament (at least 5 rounds) with at least two real models. Pass: agents change their
code in every round, read the round logs, and score changes across rounds exceed the noise floor from
C4.
