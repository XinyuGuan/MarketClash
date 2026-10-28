# Benchmark Protocol · version 1.0 · 2026-10-28

This protocol fixes how MarketClash tournaments are run and how their bots and models are scored. It
was written before the first tournament on market v2 (step 5), so that no score is chosen after the
results are known. It complements the market validation protocol
([`validation-protocol.md`](validation-protocol.md)), which decides whether a market can be used at
all.

The research question is whether AI-written trading programs really get better. "Better" means
higher profit in markets and against opponents the agents did not train on, not only winning the
tournament they played (RQ1). C6 showed why the difference matters: its agents' tournament progress
reversed in every other market ([`results/c6-rankings.md`](../results/c6-rankings.md)).

## Markets

- **Training market: v2** ([`markets/v2.json`](../../codeclash/arenas/marketclash/markets/v2.json)).
  - The arena plays it, and the agents' workspace simulates it (`runtime/market_params.json`).
  - Agents can read its full source and parameters.
  - Its scorecard: [`results/scorecard-v2.md`](../results/scorecard-v2.md).
- **Held-out family H.** The accepted configurations in `markets/heldout/` at this protocol's commit,
  listed below.
  - They come from `tools/heldout_markets.py`: v2's engine and trader types, with parameters drawn
    around v2, P1's dealers re-fitted, and every Tier A check passed that v2 passes.
  - They lie outside the workspace, and agents are not told about them.
- **v1** is reported only to compare with C6.

**Held-out family, version 1:** 13 configurations, accepted from 36 candidates (DEVLOG 034 and 038).
For comparison, v2 has 2 market makers, 10 noise, 3 momentum, 5 fundamental and 1 informed trader,
σ = 2 and θ, ρ = 0.8105, 0.1364.

| Configuration | Market makers | Other traders | Fundamental σ per step | Dealers' θ, ρ |
|---|---|---|---|---|
| 09 | 1 | 14 noise, 2 momentum, 6 fundamental, 2 informed | 1.763 | 0.5892, 0.0411 |
| 10 | 1 | 14 noise, 5 momentum, 5 fundamental, 1 informed | 2.29 | 0.5142, 0.0394 |
| 11 | 1 | 9 noise, 5 momentum, 3 fundamental, 2 informed | 2.881 | 1.1242, 0.1436 |
| 12 | 3 | 9 noise, 2 momentum, 6 fundamental, 2 informed | 2.345 | 0.7457, 0.104 |
| 14 | 2 | 8 noise, 4 momentum, 6 fundamental, 1 informed | 2.427 | 0.8139, 0.1899 |
| 18 | 1 | 9 noise, 1 momentum, 3 fundamental, 1 informed | 1.829 | 0.6785, 0.0373 |
| 19 | 3 | 10 noise, 3 momentum, 5 fundamental, 2 informed | 1.564 | 1.0023, 0.1085 |
| 20 | 1 | 12 noise, 2 momentum, 6 fundamental, 2 informed | 2.39 | 0.5569, 0.024 |
| 22 | 2 | 13 noise, 4 momentum, 4 fundamental, 2 informed | 2.404 | 0.781, 0.2108 |
| 27 | 2 | 13 noise, 4 momentum, 7 fundamental, 2 informed | 2.013 | 0.242, 0.0801 |
| 28 | 3 | 8 noise, 1 momentum, 7 fundamental, 2 informed | 2.078 | 1.1912, 0.1639 |
| 30 | 2 | 14 noise, 3 momentum, 3 fundamental, 1 informed | 2.092 | 0.5638, 0.1555 |
| 35 | 1 | 10 noise, 2 momentum, 6 fundamental, 1 informed | 1.886 | 0.6913, 0.0393 |

## Evaluation days and lineups

- **Days.** Every score uses evaluation days with seeds from 1,000,000 (`EVAL_SEED`), the same days for
  every bot in a market. Tournament day seeds lie in [10⁹, 2·10⁹), so evaluation days never appear in
  tournament logs.
- **Length.** 100 days per bot, market and lineup.
- **Execution.** Bots are agent-written, so every lineup runs inside the arena's image with
  networking disabled (`progress.run_in_docker`).
- **Versions.** Each player's distinct bot versions are rebuilt from the tournament logs, merging rounds
  whose code did not change (`tools/progress.py`). The starter is the same in every tournament.

## Scores of a bot version b

| Score | Definition | Scored for |
|---|---|---|
| S_train(b) | Static score in v2: mean daily PnL alone with the background traders | every distinct version |
| S_held(b) | Static score in H: each day's PnL averaged over the configurations of H, then over days | every distinct version |
| P_train(b) | Panel score in v2: each day's PnL averaged over the 7 members of panel version 1, each in a two-bot lineup with b | the starter and each final version |
| P_held(b) | Panel score in H: as P_train, averaged over the configurations of H as well | the starter and each final version |
| Attribution | Spread, value and holding parts of the daily PnL (`tools/attribution.py`), in v2 and in each configuration of H | the starter and each final version |

The panel is frozen in `codeclash/arenas/marketclash/panel/` (its README lists the members). It holds
our four reference bots and three of C6's bots. Tools: `tools/rankings.py` (static scores and
rankings), `tools/panel.py` (static and panel scores), `tools/attribute_versions.py`.

All differences between bots are paired over days. Intervals are 95% percentile-bootstrap intervals
over days (2,000 resamples).

## Outcomes per player

Each player is one model in one tournament. Its final version is the version in the last round.

**Primary outcomes.** For each, a claim requires the interval to exclude zero.
1. **Held-out progress.** Δ_held = S_held(final) − S_held(starter). This is the protocol's measure of
   real improvement.
2. **Transfer gap.** G = Δ_train − Δ_held, with Δ_train = S_train(final) − S_train(starter), paired
   day by day. A positive G means part of the progress is specific to the training market.

**Secondary outcomes,** reported without a claim threshold:
3. **Ranking stability.** Kendall's τ between S_train and S_held over the player's distinct versions.
4. **Panel progress.** P_train(final) − P_train(starter) and P_held(final) − P_held(starter).
5. **Tournament against absolute score.** The correlation, over rounds, between the tournament score
   and S_train of the round's version, as in [`results/c6-progress.md`](../results/c6-progress.md).
6. **Attribution of the final version.** Which part of the PnL changed from the starter.

**Comparing models.** Models are compared by P_held of their final versions, paired over days. With
k models, a difference is claimed only if its interval at level 1 − 0.05/(k(k−1)/2) excludes zero
(Bonferroni over pairs).

## Tournaments (step 5)

- The arena's defaults, with market v2. Each tournament has 15 rounds of 50 trading days, like C6.
- The agent scaffold and per-round cost cap are those of C6
  (`configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50.yaml`), apart from the
  market.
- **C7, the first tournament under this protocol.** It replays C6's pairing, DeepSeek V4 Flash
  against V4.1 Flash, with the same models, endpoint, scaffold, cost cap, rounds and days. The only
  change is the market (`configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50__v2.yaml`).
  - With the models held fixed, C6 and C7 differ only in the market, v1 or v2.
  - Further pairings and repeats are decided, and recorded in the DEVLOG with their configs, before
    they run.
- **The C6 dry run.** C6 is scored with the same tools before C7 runs, to check the panel and the
  pipeline. For C6, the training market is v1. A problem found there is fixed in a new protocol
  version before C7 is scored.

## What is fixed

The markets of H, panel version 1, the evaluation days, the scores and the outcomes are fixed by this
version. A change needs a new protocol version, with a DEVLOG entry that gives the reason, before the
tournament it applies to. Results already scored under version 1 are not re-scored silently.

## Known limitations

- **v2 is imperfect.** It fails A1 (short-horizon returns are predictable) and A5 (a 16-share
  metaorder over 100 steps has no significant impact). The configurations of H fail A1 too.
- **H shifts parameters, not mechanisms.** It uses the same engine and trader types as v2, so it tests
  generalization to new parameters, not to a different market model. A cross-engine check, such as
  ABIDES ([`results/abides-rmsc04.md`](../results/abides-rmsc04.md)), is a later step (RQ3).
- **The acceptance rule selects.** Candidates whose dealer fit has no fixed point, or whose book is
  often one-sided, are excluded. H therefore represents markets where P1 is well defined.
- **The panel's C6 bots were built for v1.** They measure robustness against plausible agent
  strategies, not against the strongest possible ones.
- **Tournament variance.** One tournament per pairing does not measure how much a model's outcome
  varies between tournaments.
