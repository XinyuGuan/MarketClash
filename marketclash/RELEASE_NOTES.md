# Release Notes

## v1 · 2026-10-27 · Meaningful competition

Every criterion of the [v1 checkpoint](doc/v1-checkpoint.md) passes (C0–C6), including a first
15-round tournament with real models. Details are in [`DEVLOG.md`](DEVLOG.md), entries 005–011.

### What is new

- **Reference bots** (`codeclash/arenas/marketclash/baselines/`, not visible to agents):
  - five strategies: no trading, a naive market maker, an inventory-aware market maker, momentum,
    and mean reversion;
  - three exploit probes: order spam, marking the close, and its control.
- **Tools** (`codeclash/arenas/marketclash/tools/`):

  | Tool | What it does |
  |---|---|
  | `evaluate.py` | Paired multi-day evaluation with bootstrap intervals |
  | `checkpoint.py` | Runs the v1 checkpoint experiments |
  | `inspect_tournament.py` | Checks a tournament's logs |
  | `progress.py` | Static, head-to-head progress and versus-opponent scores for every bot version, run in Docker without network |
  | `matchup.py` | Explains a head-to-head result (price priority, edge, markout, counterparties) |
  | `stylized_facts.py`, `calibrate_market.py` | Stylized-facts check and calibration grid search |

- **Market options** (`--market-params`, or the arena's `market_params`), all off by default:
  - market makers that learn from order flow, or that anchor on value;
  - a latent activity process that scales volatility, jumps and noise-trader activity;
  - any background-trader or fundamental parameter.
- **Immediate-or-cancel limit orders** (`"ioc": true`).

### Fixes and behaviour changes since v0

v0 numbers are not comparable with v1.

- **The market.** A lone far-away quote can no longer move it: the reference price ignores very
  wide spreads, and background market orders are price-protected.
- **Fairness and pairing.**
  - Execution priority uses one random stream per participant, so adding or removing a participant
    does not reorder the others (common random numbers across lineups).
  - Bot processes start in a seeded random order: under load, timeouts used to hit the bot spawned
    last.
  - The bot startup timeout is 60 s: a slow start used to cost a validated bot a whole day.
- **Bots can no longer learn the day's seed:**
  - round seeds are hashed from a tournament seed kept outside the agent containers;
  - the runner reads the seed from a root-only file instead of the command line;
  - day logs are root-only while a round is played;
  - bots receive a hashed RNG seed instead of the day seed.
- **Bots are isolated from each other.** Each runs as its own user. In arena runs, each bot's
  directory is private while the round is played (`--isolate-bots`), and ownership is restored
  afterwards.
- **Agent internet** is now cut off during edits on macOS with colima too (upstream
  `codeclash/utils/internet_control.py`).

### Results

- **v1 checkpoint** ([`results/checkpoint.md`](results/checkpoint.md)):
  - reference strategies separate, with an identical ranking on two seed sets;
  - two copies of one bot show no significant difference;
  - tournaments use 50 days per round;
  - order spam earns nothing, and marking the close does not pay under the default mark.
- **C6 tournament**, DeepSeek V4 Flash vs. V4.1 Flash, 15 rounds of 50 days, $0.885
  ([`results/c6-deepseek-flash.md`](results/c6-deepseek-flash.md)):
  - all log checks pass;
  - agents read the logs and fixed their bugs;
  - an agent in an earlier, aborted attempt inferred the old seed schedule and tuned on the coming
    round's days.
- **Progress evaluation** ([`results/c6-progress.md`](results/c6-progress.md)):
  - both agents improved in absolute terms, 3.8× and 5× the starter bot at their best;
  - tournament scores correlate with static scores (0.92 and 0.94);
  - head-to-head wins can overstate progress. V4 Flash's round-14 bot beats its round-8 bot by
    $28.5/day while being no better alone. It wins by taking price priority, which leaves the older
    bot with adversely selected flow
    ([`results/c6-matchup-r14-r8.md`](results/c6-matchup-r14-r8.md)).
- **Calibration** ([`results/calibration.md`](results/calibration.md)):
  - the default market fails two stylized facts: return autocorrelation, and persistent volatility
    clustering;
  - a candidate with value-anchored market makers passes four of five on held-out seeds;
  - the candidate is recorded but not adopted.

### Known gaps

- The market is not calibrated by default. Persistent volatility clustering (F4) is open, and in an
  efficient market only market making earns, which narrows the strategy space.
- Wall-clock decision timeouts are rarely but measurably affected by machine load; charging bots
  for CPU time is the planned fix.
- Not yet built: Plackett–Luce ranking, manipulation detectors (RQ2), cross-environment comparison
  (RQ3).
- After changing the runtime, rebuild the image: `docker rmi codeclash/marketclash`.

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
