# C6 Under Benchmark Protocol 1.0: The Dry Run

The protocol ([`doc/benchmark-protocol.md`](../doc/benchmark-protocol.md)) scores C6 with the same tools before C7 runs, to check the
panel and the pipeline. C6 was played in v1, so v1 is its training market here. H is the
protocol's held-out family of 13 configurations.

**Runs.** All bots ran inside the arena's image without network, 100 evaluation days per lineup from
1,000,000.

| Tool | What | Lineups |
|---|---|---|
| `rankings.py` | static scores of C6's 17 distinct versions in v1, v2 and H | 255 |
| `panel.py` | panel scores in v1, all 17 versions | 136 |
| `panel.py` | panel scores in H: the starter and the two final versions | 312 |
| `attribute_versions.py` | attribution in H: the same three versions | 39 |
| `outcomes.py` | the protocol's outcomes, from the results above | none |

The static runs are shared between `rankings.py` and `panel.py`. Raw values:
[`c6-dry-run/`](c6-dry-run/).

## Pipeline checks

- **Reproduction.** Every lineup ran 100 days. In v1, all 17 versions are identical day by day to the
  progress evaluation's static runs ([`c6-progress.md`](c6-progress.md)).
- **Timeouts and errors.** The runs had 686 distinct lineups of 100 days of 1,000 steps.
  - There were 9 decision timeouts in total: 6 in scored bots and 3 in panel members. The runner
    counts each timeout as an error too.
  - V4 Flash r7 raises its own exception 25 times a day, in every lineup, as in the progress evaluation.
  - Apart from these, there were no errors.

## Primary outcomes (training market v1)

Final version minus the starter, paired over days, with 95% intervals.

| Player | Final | Δ_train | Δ_held | Transfer gap G |
|---|---|---|---|---|
| V4 Flash | r14 | +11.32 [+8.34, +14.40] | **−57.22** [−59.14, −55.18] | **+68.54** [+65.16, +72.14] |
| V4.1 Flash | r4 | +12.50 [+9.67, +15.21] | **+21.54** [+13.76, +29.04] | −9.04 [−17.24, −0.98] |

**Per configuration, Δ_held:**
- V4 Flash is worse than the starter in 11 configurations, from −16 (09) to −149 (19) per day. It is
  not significantly different in 27 and better in 30 (+19.79).
- V4.1 Flash is better in 7 configurations: 11, 12, 14, 19, 22, 28 and 30. It is worse in 5 (09, 10, 20,
  27, 35) and not significantly different in 18. Four of its five losses are in single-dealer
  configurations.

## Secondary outcomes

**Ranking stability.** Over V4 Flash's 15 versions, Kendall's τ between S_train and S_held is 0.12.
V4.1 Flash has only 3 distinct versions, too few for a rank correlation. Market by market, over all 17
versions, τ is:

| Pair of markets | Median τ | Range |
|---|---|---|
| v1 against each configuration of H | −0.13 | −0.25 to 0.53 |
| v2 against each configuration of H | 0.40 | 0.12 to 0.75 |
| v1 against v2 | 0.18 | |

**Panel progress** (final minus starter):

| Player | P_train (v1) | P_held |
|---|---|---|
| V4 Flash | +10.05 [+8.10, +12.14] | −57.87 [−59.74, −55.83] |
| V4.1 Flash | +10.39 [+7.99, +12.78] | +36.35 [+29.50, +43.04] |

**Comparing the models.** P_held(V4 Flash r14) − P_held(V4.1 Flash r4) = −94.22 [−101.85, −86.07].
This is one pair, so the level is 95%. V4.1 Flash's final version is the better one in H.

**Attribution in H.** Means over the 13 configurations, in $ per day:

| Version | PnL | spread | value | holding | mean \|final position\| |
|---|---|---|---|---|---|
| starter | +2.32 | +14.19 | −11.78 | −0.09 | 12.6 |
| V4 Flash r14 | −54.90 | +46.21 | **−101.29** | +0.18 | 1.6 |
| V4.1 Flash r4 | +23.86 | +12.66 | **+10.59** | +0.61 | 34.9 |

- **V4 Flash's loss is adverse selection.** The value part is −101 per day, as in v2
  ([`c6-rankings.md`](c6-rankings.md)).
- **V4.1 Flash earns from the value part, mainly with 2–3 dealers.** Its mean PnL is +36.82 in the
  seven configurations with 2–3 market makers and +8.74 in the six with one.

## Checks of the panel

- **The panel orders versions like the static score in the training market.** In v1, Kendall's τ
  between the static and panel scores over the 17 versions is 0.84. In H, the three versions keep
  their order under both scores.
- **The results do not depend on the C6 members.** With only our four members, P_held progress is
  −51.84 [−53.88, −49.62] for V4 Flash and +29.49 [+21.86, +36.54] for V4.1 Flash.
- **The C6 dry run is not independent of the panel.** Two members are C6's final versions, so each
  final meets an identical copy of itself once.
  - For V4 Flash r14 that lineup is its worst: −117 per day in H, and the copy loses as much.
  - C7's bots are not panel members.
- **Panel scores can exceed static scores.** Members that lose in H trade with the bot being scored.
  Momentum loses the most: −58 per day alongside V4.1 Flash r4.

## Outcome of the dry run

The pipeline is ready for C7, and protocol 1.0 stands unchanged.

One gap was found. No tool computed the transfer gap or the per-player τ: they had been computed by
hand. `tools/outcomes.py` now computes every outcome of the protocol from the outputs of
`rankings.py` and `panel.py`. For C6 it reproduces the hand-computed values exactly.
