# Reference panel

Fixed opponents for scores that can be compared across tournaments and models
(`tools/panel.py`, `marketclash/doc/benchmark-protocol.md`). A bot's panel score is its mean daily
PnL in two-bot lineups with each member in turn, on the evaluation days, in each market.

The panel is frozen. `panel.json` records each member's SHA-256 hash, and the tool refuses to run if a
file has changed. A different panel needs a new version of `panel.json`, and scores from different
versions are not comparable.

| Member | Origin | What it does |
|---|---|---|
| `starter` | ours | The arena's starter bot (`runtime/trader.py`). It quotes 2 shares 5 ticks either side of the mid every 10 steps. |
| `inventory_mm` | ours | `baselines/inventory_mm.py`. A market maker that shifts its quotes against its inventory (Avellaneda–Stoikov). |
| `momentum` | ours | `baselines/momentum.py`. A taker that follows 20-step moves of more than 10 ticks. |
| `mean_reversion` | ours | `baselines/mean_reversion.py`. A taker that bets against deviations from a slow moving average. |
| `c6-v4-flash-r11` | C6, agent-written | deepseek-v4-flash, round 11. An adaptive market maker, and the most robust C6 bot outside v1. |
| `c6-v4-flash-r14` | C6, agent-written | deepseek-v4-flash, final version. An adaptive market maker with flow detection. |
| `c6-v4.1-flash-r4` | C6, agent-written | deepseek-v4.1-flash, final version. Fair-value mean reversion, built on v1's fundamental. |

The members cover three kinds of strategy:
- market making: `starter`, `inventory_mm`, and C6's two V4 Flash bots;
- trend following: `momentum`;
- value and reversion: `mean_reversion` and C6's V4.1 Flash bot.

The C6 bots are what agents actually wrote, and their scores in v1, v2 and the held-out markets are in
`marketclash/results/c6-rankings.md`. Our four members are copies of the files named above, made when the
panel was fixed.

**Safety.** `c6/` holds agent-written code. It runs only inside the arena's image with networking
disabled, as `tools/panel.py` does. It is kept byte for byte, so it is excluded from linting.

**Visibility.** The panel lies outside `runtime/`, the directory that becomes the agents' workspace, so
agents never see it.
