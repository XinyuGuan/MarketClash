# Release Notes

## v0 · 2026-10-27 · Arena skeleton

First runnable version of the MarketClash arena on top of CodeClash.

### What is included

- **Market engine** (`codeclash/arenas/marketclash/runtime/`, which becomes the agent's `/workspace`):
  - limit order book with price-time priority, limit and market orders, cancellations, and
    self-trade prevention;
  - a fundamental value that mean-reverts with random jumps; its long-run level is redrawn every day,
    so it cannot be memorized;
  - five background trader types: noise, market maker, momentum, fundamental, informed;
  - a starter bot (`trader.py`) and a rules README for agents.
- **Sandbox**: each bot runs in its own process, privileges are dropped to `nobody`, processes talk
  only through JSON, and there is a memory cap, a per-step timeout and an error budget.
- **CodeClash integration**: arena class, Dockerfile, test config, documentation page, 22 unit tests.

### Verification

- All 231 arena unit tests pass, 22 of them new.
- Docker end to end: 3 dummy players over 3 rounds (round 0 plus 2 rounds); every round produced
  scores; about 2 minutes in total.
- With the same seed, swapping the order of the bots produces byte-identical logs.
- Bots that raise exceptions, time out, return invalid actions, exit their own process, or fail to
  import are isolated and do not affect the other bots.
- A deliberately malicious bot inside the container tried to overwrite the results file and to kill
  the runner; both were refused (`PermissionError`).

### Issues found along the way

- **CodeClash requires an `origin` remote**: when CodeClash creates a player it runs
  `git fetch origin`. Our workspace had no origin, so the first Docker run failed at that step. The
  image now contains a local bare repo that serves as origin. The CybORG and Bomberland Dockerfiles
  also lack an origin and may have the same problem (not verified).
- **High noise**: three bots with identical code still scored $0.04 to $3.49 apart within one round,
  consistent with what we saw in Figgie. We still need to estimate how many days per round are
  needed for scores to be reliable.

### Provisional decisions to review

All provisional decisions are recorded in [`DEVLOG.md`](DEVLOG.md), together with the full list of
changes, verification and open issues. The four most important:

1. Inventory at the close is valued at the fundamental value, so manipulating the closing price
   does not pay. To study marking the close, switch the mark to the last trade price.
2. The fundamental price path is not written to the logs by default, and the public trade tape is
   anonymous. However, every bot's PnL and fill details are visible to all agents, because CodeClash
   sends the whole round log to everyone.
3. Within a round all bots face the same trading days; each round uses new days, so agents cannot
   memorize price paths.
4. 0.05 s timeout per step; position limit of ±50 shares.

### Known gaps

- At runtime a bot can read the other bots' code.
- No limits on CPU time or process count.
- Market parameters are not tuned yet, and stylized facts have not been validated.
