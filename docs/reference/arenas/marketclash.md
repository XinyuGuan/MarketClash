# MarketClash

Synthetic equity-market arena: submitted bots trade one asset by default, or a configured multi-asset market, alongside a
population of background traders, and are scored by profit.

## Overview

The market is a continuous double auction with price-time priority, limit and market orders,
cancellations and self-trade prevention. The asset has a hidden fundamental value with Poisson-arriving
jumps; its starting level is drawn anew every day. In the default market version (v2) it is a random walk
within the day; in v1, the C6 tournament's market, it reverts to the day's level
(`codeclash/arenas/marketclash/markets/README.md`).
Background traders (zero-intelligence noise traders, market makers, momentum traders, fundamental
traders with a noisy view of the value, and informed traders with an exact view) provide liquidity
and price discovery.

Time is discrete: at every step all participants decide from the same snapshot and their actions are
applied in a seeded random order, so wall-clock speed gives no advantage. The trusted runtime runs each
bot in its own process as an unprivileged user and exchanges JSON messages with it.

## Implementation

::: codeclash.arenas.marketclash.marketclash.MarketClashArena
    options:
      show_root_heading: true
      heading_level: 2

## Agent Interface

Your bot must be a Python file named `trader.py` that defines `on_step(observation)` and returns a
list of actions:

```python
def on_step(obs):
    return [{"type": "limit", "side": "buy", "price": obs["best_bid"], "qty": 1}]
```

Supported actions are `limit` (optionally immediate-or-cancel), `market`, `cancel` and `cancel_all`. Prices are integer ticks
(1 tick = $0.01). The workspace `README.md` documents every observation field and limit.

## Configuration Example

```yaml
tournament:
  rounds: 2
game:
  name: MarketClash
  sims_per_round: 3          # trading days per round
  n_steps: 500               # steps per trading day
  seed: my-secret            # tournament seed (optional; random if omitted); round seeds are hashed from it
  decision_timeout: 0.05     # seconds per on_step call
  background: noise=10,mm=2,momentum=3,fundamental=5,informed=1
  mark: fundamental          # closing price for inventory: fundamental | last | mid
  market: v2                 # market version: v2 (default) | v1
players:
  - agent: dummy
    name: p1
  - agent: dummy
    name: p2
```

## Scoring

A day's score is the bot's PnL in dollars: cash plus inventory valued at the closing mark (by default
the fundamental value). The round score is the mean daily PnL; the winner has the highest mean.
`market_results.json` also reports PnL standard deviation, a daily Sharpe ratio, maximum drawdown,
final inventory, order/fill counts, rejected orders and bot errors.

## Smoke Test

```bash
uv run codeclash run configs/test/marketclash.yaml
```

Run it from the repository root: the Dockerfile copies `codeclash/arenas/marketclash/runtime/` into
the image. The image is cached, so remove it (`docker rmi codeclash/marketclash`) after changing the
runtime.

--8<-- "docs/_footer.md"

## Multi-asset markets

Set `game.market: multi-pair-v1` or `multi-basket-v1`. The arena selects the independent multi-asset
engine, versioned `codeclash/marketclash:multi-v1` image and matching workspace/validation schema.
Rules: `codeclash/arenas/marketclash/runtime/multi/README.md`. Test config:
`configs/test/marketclash_multi.yaml`; two-model, five-round config:
`configs/pvp/MarketClashMulti__deepseek.yaml`.

Use `multi_baselines/` rather than the frozen single-asset panel for these markets.
