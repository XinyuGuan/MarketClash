---
title: "MarketClash: Do Trading Bots Written by LLM Coding Agents Really Improve?"
subtitle: "CS329Z course project · interim report"
author: "Xinyu Guan (Stanford)"
date: "2026-10-31 (code at 2169034)"
toc-title: "Contents"
---

# Summary

**Question.** In CodeClash, two AI coding agents take turns editing their own programs. The two programs then play each other in an arena, and models are ranked by wins. When an agent "improves" in such a tournament, has its program really become better, or has it only learned to beat this opponent in this market?

**Method.**

- **The arena.** We added an arena to CodeClash, MarketClash: a synthetic stock market matched by a limit order book, with 21 rule-based background traders. Each agent writes a trading bot, and each round goes to the bot that earns more per day.
- **The markets.** We validated the market against a checklist fixed in advance, to rule out ways to earn without skill, and arrived at two training markets, v1 and v2.
- **The scoring.** Every version of every bot is scored, under an evaluation protocol fixed in advance, in markets and against opponents the agents never saw.

**Experiments.**

- DeepSeek V4 Flash against DeepSeek V4.1 Flash, three tournaments of 15 rounds in each of v1 and v2: six tournaments, C6–C11, for about $6.5 of model cost.
- Every version was rescored in two held-out families:
  - H, with v2's mechanisms, 13 configurations;
  - H_v1, with v1's mechanisms, 26 configurations.

**Main results.**

1. **Whether a bot earns in unseen markets depends mostly on whether those markets share the training market's mechanisms.**
   - Of the 12 final versions, 10 do worse in the held-out family whose mechanisms differ from the training market than in the one that shares them: all 6 trained in v2 and 4 of the 6 trained in v1. The exceptions are C6's V4.1 (H +21.5, H_v1 +15.8, overlapping intervals) and C8's V4, which loses to the starter in both. The size of the gain varies widely between tournaments; the direction of this drop does not.
   - Three final versions trained in v1 earn $57–83 a day less than the starter bot in H.
   - In the 13 configurations of H_v1 that share every parameter with H and differ only in mechanisms, these losses mostly vanish: −57 → −1.4, −83 → +0.4 (n.s.), −66 → +20.
   - Conversely, five of the six final versions trained in v2 lose to the starter in those 13 configurations.
2. **Only 3 of the 12 final versions beat the starter in both families.**
3. **Tournaments mostly identify the better model.**
   - By rounds won, the tournament names the model with the better final version in H in 5 of 6 tournaments, and in H_v1 in 6 of 6.
   - It says nothing about how large an improvement is, or which version transfers. Two versions that gained more than $170 a day in training lose $66 and gain $127 in H.

**Conclusion.**

- A single held-out family is not enough to judge whether a program really improved: the answer changes with the distance between the held-out markets and the training market. Evaluations should report several families at different distances.
- On the current data, the strong claim "CodeClash's model rankings are wrong" does not hold. Neither does "tournament scores measure how good a program is".

# How to Read This Report

- **Section 1** introduces CodeClash and explains order books, spreads and market makers for readers without a finance background.
- **Section 2** gives the research question, the motivation and related work.
- **Section 3** is the technical description: the engine, the background traders, how the two training markets came about, how the markets were validated, how the held-out families were generated, and how the protocol scores bots.
- **Section 4** gives the run procedure, with commands that can be copied as they are.
- **Section 5** gives the results; **Section 6** the analysis, threats to validity and limitations.
- **Sections 7–9** give next steps, the timeline, and the log of incidents and fixes.
- **The appendices** give a glossary, the codebase architecture, reproduction from scratch, the changes to CodeClash core, the pre-registrations and amendments, and the main source code.

Money is in dollars per day: a bot's profit or loss over one trading day, averaged over many days. Square brackets give 95% confidence intervals. A value is significant if its interval excludes zero, and marked "n.s." otherwise.

# 1. Background

## 1.1 CodeClash

CodeClash, by John Yang and colleagues, is a framework for evaluating AI coding agents.

- **Play.** Each agent maintains a codebase. A tournament has many rounds, each in two phases:
  1. an **edit phase**, in which each agent reads logs and edits its code in its own container, within a step limit;
  2. a **competition phase**, in which the two codebases play each other in an arena (a game), and the higher score wins the round.
- **Ranking.** Models are ranked by wins. CodeClash already has arenas such as BattleSnake, CoreWar and RoboCode.
- **The open question.** A win only shows that a program beat this opponent in this game. If programs win by exploiting the game or the opponent, the ranking does not measure coding ability.

## 1.2 A Finance Primer

MarketClash simulates a stock exchange. These terms are enough to read the report.

- **Limit order.** "Buy 3 shares at no more than $100.05" is a buy limit order; sell orders are the same the other way.
- **Order book.** The resting limit orders, sorted by price. The highest buy price is the **best bid**; the lowest sell price is the **best ask**.
- **Mid and spread.** The mean of bid and ask is the **mid**; ask minus bid is the **spread**. The smallest price step here, a **tick**, is one cent.
- **Matching.** A new buy order at or above the best ask trades at once, at the resting order's price. Orders at the same price trade first come, first served: **price-time priority**.
- **Makers and takers.** A resting order is a maker; an order that trades on arrival is a taker. Takers pay the spread (buy at the ask, sell at the bid); makers earn it.
- **Market maker.** A trader who quotes both sides and lives off the spread. Its risk is **inventory**: if others sell it too much, it holds many shares and loses when the price falls.
- **Fundamental value.** What the stock is "really" worth. Here it is a hidden random process. Prices move around it but are not equal to it.
- **PnL.** At the end of a day, cash plus the position valued at the closing fundamental is the day's profit or loss. Every day starts with no position and no cash.
- **Market impact.** Buying a lot pushes the price up, so each further share costs more. In real markets impact grows roughly as the 0.4–0.7th power of order size.
- **Free lunch.** If a simple rule, such as "buy after a 20-step rise", earns money without any skill, the market has a loophole. In such a market, "the bot improved" may only mean "the bot found the loophole".

## 1.3 MarketClash at a Glance

![How MarketClash works. Step 1: two AI coding agents improve their trading bots over a 15-round CodeClash tournament in one training market, with 21 rule-based background traders and a hidden fundamental value. Step 2: after the tournament, every saved version is rescored in the training market, in the held-out families H and H_v1, and against a frozen panel of opponents the agents never saw.](figures/fig-cartoon.png){width=100%}

- **The market.**
  - A trading day has 1,000 steps. At each step, every participant decides on the same snapshot of the book, and the decisions are applied in random order, so speed gives no edge.
  - There are 21 background traders: 2 market makers, 10 noise traders, 3 momentum traders, 5 fundamental traders and 1 informed trader.
- **The agent's task.** Write a Python function `on_step(obs)`. At each step it gets the book, the trades and its own position, and returns orders to place or cancel.
- **The game.**
  - Each round, the two bots trade 50 days in the same market, and the one with the higher mean daily PnL wins.
  - A tournament has 15 rounds. In round 0 both players use the same starter bot.
- **What we added.**
  - the arena;
  - two validated training markets, v1 and v2;
  - two held-out families, H and H_v1;
  - a frozen panel of 7 opponents;
  - an evaluation protocol fixed in advance, with its scoring tools.

# 2. Motivation and Research Question

## 2.1 Research Question

**RQ1:** Do the trading bots written by agents really improve? "Really improve" means they earn more in **markets they were not trained in** and against **opponents they have not seen**, not only that they win their own tournament.

We split it into three measurable quantities:

- **Training progress** (Δ_train): how much more a final version earns per day than the starter, in the tournament's market.
- **Held-out progress** (Δ_held): the same comparison in markets the agents never saw.
- **The difference** (G = Δ_train − Δ_held), the **transfer gap**. The larger G, the less of the tournament's progress carries over.

## 2.2 Why It Matters

- **Rankings may measure the wrong thing.** CodeClash ranks by wins. If wins come from exploits, the ranking measures the ability to overfit, not coding ability.
- **This setting invites exploits.** Agents can read the engine's source and the market's parameters. This is allowed by design, just as a developer can read documentation.
  - In the first tournament, C6, agents read the background traders' source in 23 of 30 edit turns.
  - V4.1 Flash read from the source that the fundamental reverts, and built its strategy on that.
- **Finance knows the problem.** Backtest overfitting is an old problem in quantitative trading: a strategy that looks good on past data fails on new data.
- **"Winning is not improving" is too obvious to be a finding.** We ask more specific questions:
  - How common is it, and how large?
  - Does it change which model looks better?
  - Can it be detected in advance?

## 2.3 Related Work

- **CodeClash** (Yang et al.): arena-based evaluation of coding agents, ranked by tournament wins. We use its framework and the mini-swe-agent scaffold, adding one arena and two generic fixes.
- **Overfitting to opponents in multi-agent RL** (Lanctot et al. 2017): policies trained against fixed opponents fail against new ones. This motivates scoring against a panel of unseen opponents.
- **Backtest overfitting** (Bailey, López de Prado et al.): choosing strategies repeatedly on the same data inflates in-sample performance. This motivates fixing the held-out markets and the checks in advance.
- **Market simulators:** ABIDES (Byrd et al.), PAMS and PyMarketSim. We read their background-trader designs, and ran ABIDES's RMSC04 configuration under MarketClash's checks as a reference (Section 3.6).
- **Stylized facts** (Cont 2001; Lillo & Farmer 2004; Tóth et al. 2011, 2015): real returns are unpredictable and fat-tailed, volatility clusters, and impact grows as the 0.4–0.7th power of size. We use these ranges to check how realistic the synthetic market is.
- **Information models of market making** (Glosten & Milgrom 1985; Kyle 1985; Madhavan, Richardson & Roomans 1997): dealers learn value from order flow. v2's dealers follow this idea.
- **Self-improving agents overfitting their evaluation:** several reports find that agents that repeatedly improve against one evaluation learn its particulars.

We found no work that systematically measures transfer for LLM-written code in arenas.

## 2.4 Contributions

1. **A validated market arena.** The checklist was fixed before testing. Each change to the market's mechanisms was proposed, with predictions, before it was tested and adopted or rejected.
2. **An evaluation protocol fixed in advance.** It has unseen held-out markets, a frozen panel of opponents, paired statistics and a reproduction check.
3. **Results of six tournaments in two held-out families,** and a finding that should generalize: conclusions about transfer depend on how far the held-out markets are from the training market.
4. **Two generic fixes to CodeClash:**
   - a prompt that outgrows the model's context window now ends the turn instead of the tournament;
   - agent internet is now cut off on macOS with colima.


# 3. Technical Description

Paths are relative to the repository root. `MC/` stands for `codeclash/arenas/marketclash/`.

## 3.1 Architecture

```
CodeClash tournament: uv run codeclash run <config> -o logs/cN
│
├─ Player containers (one per agent, kept for the whole tournament)
│    /workspace = a copy of MC/runtime/, a git repository
│    Edit phase: mini-swe-agent, at most 30 model calls, no internet
│    Can read: the engine's source, README, market_params.json, /logs/rounds/<earlier rounds>/
│
├─ Validation: py_compile → import trader.py → one on_step call (within 10 s)
│    failure = forfeit of the round
│
└─ Game container: the trusted run_market.py, 50 days × 1,000 steps
     two bots + 21 background traders
     one process per bot, its own user ID, JSON over a pipe, 0.05 s per step
     result: mean daily PnL over 50 days; the higher one wins the round

Scoring after the run (driven from the host; agent code only runs in docker run --network none)
  inspect_tournament → progress → rankings → panel → attribute_versions → outcomes
  → compare_heldout (H against H_v1)
```

**What each part does:**

- **CodeClash core** (`codeclash/`): reads the config, builds containers, runs the agents and records each round. This fork changes it in two places (Appendix D).
- **The arena** (`MC/marketclash.py`): tells CodeClash how to validate code, run a round and read the result.
- **The engine** (`MC/runtime/`): the market itself. It contains the order book that matches buyers and sellers, the fundamental process that generates the stock's true value, the background traders that stand in for other market participants, the sandbox that limits what a bot can do, and the command-line runner that plays one simulation. This code is copied unchanged into every agent's workspace, so an agent can run simulations locally and test its bot before submitting it.
- **The scoring tools** (`MC/tools/`): run on the host after a tournament. They read the logs and rerun every version inside Docker.

## 3.2 The Engine

### Time and order of execution

- **Days and rounds.** A day has 1,000 steps and a round 50 days. Days are independent: each has a new seed, new bot processes, and position and cash start at zero.
- **Synchronous decisions.** At each step every participant decides on the same start-of-step snapshot (`MC/runtime/market/simulation.py:249-301`):
  1. the fundamental moves;
  2. the snapshot is built;
  3. the bots decide in parallel against one shared deadline;
  4. the background traders decide;
  5. each participant draws a number from its own random stream, and the participants' action lists are applied whole, in the order of their draws.
- **Common random numbers.** Since each participant has its own ordering stream, adding or removing one does not reorder the others. Two versions compared on the same days therefore differ only through their code. A test checks this (`tests/arenas/test_marketclash_engine.py`).

### Orders and matching (`MC/runtime/market/orderbook.py`)

- **Units.** Prices and quantities are integers; one tick is $0.01.
- **Actions:**
  - `limit`, optionally with `ioc: true` (fill what you can, cancel the rest at once);
  - `market` (any unfilled part is dropped);
  - `cancel` (by `order_id`, own orders only);
  - `cancel_all`.
- **Matching** is a continuous double auction with price-time priority, at the maker's price.
- **Self-trade prevention.** If the head of the best opposite level is the participant's own order, the rest of the incoming order is cancelled.
- **Reference price.** The reference price is the mid while the spread is at most 30 ticks, and keeps its last value otherwise. This keeps a single far-away quote from moving "the market price": before the fix, a probe bot that quoted far away earned $27.59 in one day (DEVLOG 006).
- **Costs and constraints.** There are no fees and no cash constraint, and shorting is allowed down to −50 shares. Cash and positions sum to zero over all participants.

### Bot limits (`simulation.py:19-24`)

| Limit | Value | Note |
|---|---|---|
| Maximum position | 50 shares | Checked conservatively: position + same-side resting orders + the new order. Also applies to market and IOC orders |
| Maximum order size | 10 shares | |
| Actions per step | 10 | Cancels count; extra actions are dropped |
| Open orders | 20 | Resting limit orders only |

Background traders are exempt.

### Day end

- **No closing auction.** After the last step, positions are valued at the **closing fundamental**, rounded.
- **Daily PnL in dollars** = (cash + position × closing fundamental) / 100.
- **Why the fundamental.** Marking at the fundamental rather than the last trade rules out pushing the close. A probe bot that sweeps the book at the last step earns $1.39 a day under last-trade marking and loses $0.76 under fundamental marking (`marketclash/results/checkpoint.md`).

### Seeds

- **String seeds.** Every random source has a string seed, such as `"<day seed>:fundamental"`, `"<day seed>:bg:noise3"` or `"<day seed>:order:<name>"`. String seeds are deterministic.
- **Bot seeds.** A bot's seed is a hash of the day seed, the same for all bots on a day. The day seed itself is never given to a bot.
- **Disjoint seed ranges:**

  | Use | Seeds |
  |---|---|
  | Tournament rounds | hashed from a secret tournament seed into [10⁹, 2·10⁹) |
  | Evaluation days | from 1,000,000 |
  | Market validation | blocks of 10,000,000 + 100,000·K |
  | Development | from 5,000,000 |

  Agents therefore never see evaluation days in tournament logs.

## 3.3 The Fundamental Process (`MC/runtime/market/fundamental.py`)

Each day draws a level M ~ Uniform(8,000, 12,000) ticks ($80–120) and sets F₀ = M. Then at each step:

```
F ← F + κ·(M − F) + σ·ε,        ε ~ N(0, 1)
with probability p: F ← F + N(0, J²)      (a jump)
F ← max(F, 1)
```

| Parameter | v1 (engine default) | v2 |
|---|---|---|
| κ (reversion speed) | 0.005, half-life about 139 steps | **0**, a random walk |
| σ (per-step volatility) | 2 ticks | 2 ticks |
| p (jump probability per step) | 0.002, two jumps a day on average | 0.002 |
| J (jump size sd) | 60 ticks | 60 ticks |

- **v1's problem.** The opening reference price is round(M), which tells everyone where the fundamental reverts to. Prices that stray from the open come back, predictably.
  - C6's V4.1 Flash final bot earned from exactly this.
  - Its docstring says the opening reference price is round(M), so the first few mids pin M down.
- **v2's fix.** κ = 0 (proposal P5): the fundamental is a driftless random walk, and knowing M forecasts nothing. Its daily standard deviation is about 106 ticks, about 1% of the price, close to an individual stock's daily volatility.

## 3.4 Background Traders (`MC/runtime/market/background.py`)

The default population is `noise=10, mm=2, momentum=3, fundamental=5, informed=1`, 21 traders, the same in v1 and v2. Only the fundamental and informed traders see the fundamental F.

| Type | What it represents | Rule | Defaults |
|----|----------|----------|------|
| **Noise** | People who trade for reasons unrelated to the stock's value, such as needing cash, rebalancing or casual retail trading. Their direction is random; most of their orders rest in the book and give it depth, and they are the main counterparties from whom liquidity providers earn the spread | Acts with probability 0.3 per step. Picks a random side and 1–3 shares. With probability 0.1 sends a market order, otherwise a limit within ±20 ticks of the reference. Cancels its oldest order once it has 5 resting | rate 0.3, max_offset 20, max_qty 3, market_prob 0.1 |
| **Market maker** (mm) | Professional dealers who always quote both a buy and a sell price, earn the spread and carry the risk of the inventory they build up. They let others trade at any time at a narrow spread, and they are a bot's most direct competitor if it also makes markets | Requotes every 5 steps: cancels, then quotes 5 shares at center ± 4 ticks. The center leans against inventory (skew 0.2 ticks per share). In v1 the center is the mid, in v2 a belief about value (below) | half_spread 4, size 5, requote_every 5, skew 0.2 |
| **Momentum** | Trend followers, such as chart-based traders, who buy after rises and sell after falls. They amplify short moves and create predictable order flow, which a bot can exploit or be hurt by | After 20 steps of history, acts with probability 0.2: buys 2 shares after a rise of more than 8 ticks over 20 steps, sells 2 after a fall | window 20, threshold 8, rate 0.2, qty 2 |
| **Fundamental** | Value investors who estimate what the stock is worth, with error, and buy when it is cheap and sell when it is dear. They are the main force pulling the price back to value; because their estimates are noisy, the price tracks value only roughly | Acts with probability 0.2. Sees F plus noise of sd 30 ticks as its estimate. Buys 2 if the ask is more than 6 ticks below it, sells 2 if the bid is more than 6 above, else rests an order at estimate ± 6 | noise_sd 30, margin 6, rate 0.2, qty 2 |
| **Informed** | Traders with accurate private information, such as insiders or those fastest to read the news. They trade only when the price is clearly wrong, which moves it toward value; whoever trades against them, a dealer or a bot, tends to lose (adverse selection) | Acts with probability 0.1 and sees F exactly. Buys 3 with IOC if the ask is below F − 10, sells 3 if the bid is above F + 10 | margin 10, rate 0.1, qty 3 |

Background "market" orders are IOC limits 20 ticks through the reference, so that a single order cannot sweep the whole book.

### v2's market makers learn from order flow (proposal P1)

v1's dealers quote around the mid and ignore who is buying. Real dealers learn from order flow: persistent buying suggests someone knows good news, so quotes should move up. P1 follows Madhavan, Richardson & Roomans (1997):

```
f_t = buy-initiated minus sell-initiated volume of the previous step (net flow)
s_t = f_{t−1} − ρ·f_{t−2}          the surprising part of the flow
b_t = b_{t−1} + θ·s_t               the dealers' belief, starting at the opening reference
quote center = round(b_t) − round(skew · inventory)
```

- **How θ and ρ are set.** They are fitted as a "rational" dealer's would be, not tuned (`MC/tools/fit_flow_learning.py`):
  - ρ is the lag-1 autocorrelation of net flow;
  - θ is a fixed point: in the market whose dealers use θ, the regression slope of (F − b) on s equals θ.
  - v2's values are θ = 0.8105 and ρ = 0.1364.
- **The long-run effect.** One share of surprising flow moves the quotes permanently by θ(1 − ρ) ≈ 0.70 ticks.
- **What it means for bots.** A bot's own aggressive orders enter the flow, so in v2 a bot that takes a lot moves the dealers' quotes.

## 3.5 The Bot Interface and Sandbox

**Interface.**

- A bot is a Python file, `trader.py`, defining `def on_step(obs) -> list[dict]`.
- The starter (`MC/runtime/trader.py`, 27 lines) cancels everything every 10 steps and quotes 2 shares at mid ± 5 ticks, leaving out a side that would breach the position limit.

**What a bot sees at each step** (`simulation.py:139-158`):

| Field | Contents |
|---|---|
| `step`, `n_steps` | the current step (from 0) and steps per day |
| `best_bid`, `best_ask` | best prices, or None |
| `bids`, `asks` | top 5 levels as `[price, total qty]` |
| `last_price` | last trade price |
| `trades` | the previous step's public trades as `[price, qty, aggressor side]`, anonymous, own trades included |
| `position`, `cash` | own position (shares) and cash (ticks) |
| `open_orders` | own resting orders |
| `fills` | own fills in the previous step |
| `limits` | the four limits |

The fundamental, the seed and counterparties' identities are never included.

**Time and errors:**

- **Time limit.** Each decision has 0.05 s of wall-clock time.
- **Timeout.** No actions that step, and one error. If the previous call is still running, the bot misses later steps.
- **An exception in `on_step`.** One error, and no actions that step.
- **Disabling.** After 25 errors in a day the bot is disabled for the rest of the day. Its orders are cancelled, but it keeps its position, which is marked at the close.
- **Immediate disabling.** A crash, invalid JSON or a message over 1 MB disables the bot at once.
- **Import.** A bot has 60 s to import.

**Isolation** (`MC/runtime/market/sandbox.py`, `MC/runtime/run_market.py`):

- **Processes.** Each bot runs in its own process and talks JSON, never pickle.
- **Users and files.** When the runner is root, each bot drops to its own user ID (60000 + i), and each bot's directory is readable only by it (mode 700). The two bots can neither read nor change each other's code.
- **Memory.** A 1,024 MB limit, on Linux only.
- **Seeds and logs.** During play the logs and the seed file are readable by root only, so bots cannot read the day's or earlier days' seeds.
- **Image.** `python:3.11-slim-bookworm`; the only third-party library is numpy 2.1.3.
- **Known gap: the game container has network access.**
  - CodeClash creates the game container with `--rm` only, not `--network none`, so in the competition phase the bots ran in a container with network access.
  - The agents' edit containers had internet cut off, and every scoring container ran with `--network none`.
  - We scanned all 4,719 Python files the agents wrote in the six tournaments: none imports a network module (socket, urllib, requests, http, httpx, aiohttp).

## 3.6 Market Validation

### Why validate

We want the market engine to be realistic for two reasons. First, what agents learn is then more likely to be a skill that also matters in real trading, such as managing inventory or recognizing informed order flow, rather than a trick that works only in this engine. More importantly, a flawed engine makes it easy for agents to exploit loopholes: a very simple strategy earns steadily, the score rises, and yet the bot has not become a better trader. Then "the bot improved" means nothing. Check A2 (simple strategies do not earn) exists to rule out such loopholes.

v1 was such a market:

- **Agents read the source.** In C6 they read the background traders' source in 23 of 30 edit turns (V4.1 Flash 15 of 15, V4 Flash 8 of 15).
- **One bot exploited v1's reversion.** V4.1 Flash's final bot holds inventory and waits for the price to revert. The holding part of its PnL is +$24.32 a day in v1, more than its total profit, and −$5.57 (n.s.) in v2.
- **One bot's gains did not carry over.** V4 Flash's final bot earns $11.32 a day more than the starter in v1, and $16–83 a day less in every other market.

**A mistake of method.**

- The first calibration (DEVLOG 011) added mechanisms until most checks passed, which amounts to fitting the market to the test.
- After it the project switched to three rules:
  - criteria fixed in advance;
  - a written proposal with predictions for every change;
  - fitness for purpose rather than a pass count.

### Validation protocol 1.0 (`marketclash/doc/validation-protocol.md`)

- **When.** Fixed on 2026-10-27 and committed before the first scorecard (`472ed26`).
- **Criteria.** The constants in `MC/tools/validate_market.py:61-98`.
- **Scorecards.** Each scorecard uses 200 background-only days. Each seed block is used once: block 0 scored v1, block 1 scored v2.
- **Statistics.** Intervals resample whole days.
- **Strategies.** All strategies in the checks are our own, never agent code.

**Tier A (must pass):**

| Check | What it measures | Pass rule |
|---|---|---|
| A1 no predictability | Autocorrelation of 5-, 10-, 20- and 50-step returns at lags 1–3: 12 statistics | every 95% interval inside (−0.10, +0.10) |
| A2 simple strategies do not earn | 8 public taker strategies, each trading alone: momentum at 4 windows, MA reversion, reversion to the open, book imbalance, order-flow following | no Bonferroni interval with a lower bound above 0 |
| A3 push-and-reverse does not earn | buy (or sell) a block, then reverse it, at 3 sizes | no Bonferroni interval with a lower bound above 0 |
| A4 room for skill | an "oracle" that sees the fundamental and takes when the price is more than 3 ticks off, minus the best public strategy | paired 95% lower bound above 0 |
| A5 impact | metaorders of 4–128 shares over 25 or 100 steps; how far the mid moves | significant for 16 shares and up, and the exponent's lower bound above 0 |
| A6 accounting | self-trades; positions and cash summed over everyone | no self-trades; sums are zero every day |
| A7 two-sided book | share of steps with both sides quoted | at least 99% |

- **Why A2 has no market makers.** Market making is excluded from A2: earning the spread from noise traders is the normal reward for providing liquidity.
- **Why A4.** It requires the oracle to beat public strategies clearly; otherwise a better program cannot be told apart from a lucky one.

**Tier B (reported with intervals, 16 items).**

- **What it covers:**
  - fat tails (kurtosis, tail index; Cont 2001: 2–5);
  - kurtosis falling with the horizon;
  - volatility clustering;
  - volume–volatility correlation;
  - long memory of order signs (Lillo & Farmer 2004);
  - the impact exponent (Tóth et al. 2011: 0.4–0.7);
  - how fast the mid follows a jump;
  - spread and depth;
  - cancellation rates;
  - background traders' PnL by type.
- **Labels.** Six items are labelled consistent, inconsistent or inconclusive against the literature range.

**Tier C (reported only).** A day has 1,000 steps and one stock, so some facts cannot appear even in principle: gain/loss asymmetry, the leverage effect, long memory of volatility, the intraday U-shape of volume.

**Change rules:**

1. **Proposal first.** Commit a proposal before implementing: the mechanism, a citation, parameter sources that are never Tier A or B outputs, and the predicted direction of every Tier A check.
2. **Development.** Test on development seeds. Sensitivity is reported, never used to choose a value.
3. **Adoption.** Adopt only if the targeted check improves and no other Tier A pass becomes a failure.
4. **Release.** Freeze and score once on the next unused block, and report the result whatever it is.

### v1's scorecard (block 0, `marketclash/results/scorecard-v1.md`)

| Check | Result |
|---|---|
| A1 | **fail**: worst is 20-step returns at lag 1, 0.441 [0.415, 0.465], a clear short-term trend |
| A2 | **fail**: 20-step momentum earns 6.79 [3.64, 9.82] a day; the other 7 strategies lose |
| A3 | pass |
| A4 | pass: oracle +63.51, 52.20 above the best public strategy |
| A5 | pass: exponents about 0.95–1.00, close to linear |
| A6 | pass |
| A7 | pass: 99.71% |

**Diagnostics before any change also found:**

- **Slow absorption, then overshoot.** The mid covers 12% of a jump after 10 steps and 86% after 100.
- **Impact.** It is linear and fully transient.
- **Order-sign memory.** It comes from herding, not from splitting large orders as in real markets.
- **The oracle.** It earns about five times as much as the best public strategy.

### From v1 to v2: five proposals (P1–P5)

All were tested on development seeds, each against an adoption rule written in advance.

| Proposal | Target | Change | Result | Decision |
|---|---|---|---|---|
| **P1** dealers learn from flow surprises | A1, A2 | the formula in Section 3.4; fitted θ = 0.777, ρ = 0.130 | A2 passes (20-step momentum from +6.30 to −25.22); A1's worst deviation from 0.44 to 0.29 | **adopted** |
| **P2** institutions that split orders | source of sign memory | 5 institutions execute Pareto-sized parents as 1-share children | memory now comes from splitting, but A7 is 98.79%, below 99% | rejected |
| **P3** replenishing the consumed side | A1 | noise traders place passive orders on the side takers consumed, with probability 0.5 | fails A2 (momentum earns again) and A5 | rejected |
| **P4** learning value traders | A1 | Kalman estimate of value, valued at the expected close (as in ABIDES) | 10-step autocorrelation almost gone, but the 50-step reversal deepens to −0.33 | rejected |
| **P5** no reversion within the day | A1's 50–100-step reversal | κ from 0.005 to 0; re-fit θ = 0.8105, ρ = 0.1364 | A1's worst deviation from 0.29 to 0.26; A2–A7 pass | **adopted** |

- **P1's fit.** Plain iteration on θ diverged in a cobweb (1.158 → 0.373 → 1.147 → … → −0.231). Amendment 1, registered before any check was measured, finds the same fixed point by bisection.
- **The P4 re-test.** After P5, P4 was re-tested under Addendum 1, registered in advance: 0.2584 against the baseline's 0.2577, far inside the uncertainty. It was rejected again.
- **No further search.** P2 and P3 were not re-tested on the new baseline, since further search "would test against the same development days again".

**v2 = v1 + P1 + P5**, `MC/markets/v2.json`:

```json
{"fundamental": {"kappa": 0.0}, "traders": {"mm": {"belief_impact": 0.8105, "flow_persistence": 0.1364}}}
```

### v2's scorecard (block 1, `marketclash/results/scorecard-v2.md`)

| Check | Result |
|---|---|
| A1 | **fail**: worst −0.267 [−0.301, −0.233], 20-step returns at lag 3 (a later reversal) |
| A2 | pass: best is reversion to the open, −15.48; 20-step momentum −32.88 |
| A3 | pass |
| A4 | pass: oracle +91.31; the best public strategy is the starter (−1.18) |
| A5 | **fail**: 16 shares over 100 steps move the mid +1.72 [−1.38, +4.70], n.s. (+8.17 on development days) |
| A6 | pass |
| A7 | pass: 99.37% |

Per the rules, A5's failure was reported and v2 was not changed.

The failure is limited in scope. Of the 8 cells A5 requires to be significant (16 shares and up, over 25 or 100 steps), only one fails: 16 shares spread over 100 steps. That cell passed on development days. More importantly, it leaves no way to earn without skill: A2 (simple strategies do not earn) and A3 (pushing the price and trading back does not earn) both pass. Its likely effect is that v2 understates the cost of building a position slowly in small pieces.

- **Where v2 falls short.** v2 is not perfect:
  - predictability moved from a short-term trend to a longer-term reversal rather than disappearing;
  - impact is not concave;
  - dealers lose money.
- **What v2 fixes.** It removes v1's free lunch (20-step momentum), and the fundamental is no longer predictable.

### ABIDES as a reference (`marketclash/results/abides-rmsc04.md`)

We ran ABIDES's standard RMSC04 configuration under MarketClash's checks: 200 sessions of 30 minutes, mapped to 1,000 steps.

| Check | Result |
|---|---|
| A1 | fails: 90-s returns at lag 1, +0.24 |
| A2 | fails: book imbalance and 50- and 100-step momentum earn |
| A6 | fails: ABIDES has no self-trade prevention |
| A3, A4, A7 | pass |
| A5 | not measured: A5 compares runs of the same day with and without the metaorder, and in ABIDES an added agent changes the latency model, so the same seed no longer gives the same day (Appendix G) |

v2's A1 deviation (0.26) is comparable with this widely used simulator's (0.24). This is a comparison under a stated mapping, not a ranking.

### Stylized facts

No real market data is used in the repository; the references are ranges from the literature.

| Fact | Reference | v1 | v2 |
|---|---|---|---|
| A1 worst autocorrelation | within ±0.10 | +0.441 | −0.267 |
| Kurtosis / tail index | > 0 / 2–5 | 19.4 / 3.38 | 19.0 / 2.76 |
| Volatility clustering (\|r\| ACF, lag 1) | > 0 | 0.265 | 0.160 |
| Volume–\|r\| correlation | > 0 | 0.291 | 0.263 |
| Impact exponent (T = 25 / 100) | 0.4–0.7 | 0.95 / 1.00 | 0.84 / 1.21 |
| Median spread | — | 5 ticks | 6 ticks |
| Cancels per trade | > 1 in real markets | 0.43 | 0.31 |

## 3.7 v1 and v2 Side by Side

| | v1 | v2 |
|---|---|---|
| Background population | noise 10, mm 2, momentum 3, fundamental 5, informed 1 | same |
| Fundamental κ | 0.005 | **0** |
| σ, jumps | 2; 0.002 / 60 | same |
| Dealers' quote center | the mid | the flow belief b_t |
| Dealers' θ / ρ | 0 / 0 | **0.8105 / 0.1364** |
| Dealers' spread, size, requote interval, skew | 4 / 5 / 5 / 0.2 | same |
| Parameter file | `{}` (engine defaults) | `MC/markets/v2.json` |
| Tier A | fails A1, A2 | fails A1, A5 |

**How the parameters reach the engine:**

1. The config sets `market: v1` or `market: v2`.
2. The arena reads `MC/markets/<name>.json` (`{}` for v1).
3. Each round passes it to the runner as `--market-params '<json>'`.
4. The agents' workspace `market_params.json` is set to the tournament's market as well (DEVLOG 045), so agents simulate the market they play in.

## 3.8 The Held-Out Families H and H_v1

### H: the protocol's held-out family (13 configurations)

**Generator** (`MC/tools/heldout_markets.py`):

- **Seed and draws.** The seed is `"marketclash-heldout-v2"`, and candidates are drawn in order. The ranges, the acceptance rule and the seed were written into the file before its first run (`838d41e`).
- **Ranges.** Parameters are drawn roughly within ±50% of v1's defaults, with κ fixed at 0 (v2's mechanism):

| Group | Range (v1 default) |
|---|---|
| Counts | noise 6–14 (10), mm 1–3 (2), momentum 1–5 (3), fundamental 3–7 (5), informed 1–2 (1) |
| Noise | rate 0.2–0.4, offset 12–28, max qty 2–4, market share 0.05–0.15 |
| Market makers | half-spread 2–6, size 3–8, requote every 3–8 steps, skew 0.1–0.3 |
| Momentum | window 10–40, threshold 5–12, rate 0.1–0.3, qty 1–3 |
| Fundamental traders | noise sd 20–40, margin 4–8, rate 0.1–0.3, qty 1–3 |
| Informed | margin 6–14, rate 0.05–0.15, qty 2–4 |
| Fundamental process | κ = 0, σ 1.5–3.0, jump probability 0.001–0.004, jump sd 40–80 |

**How candidates are accepted:**

- **Dealer fit.** Each candidate's P1 dealers are re-fitted.
- **Acceptance.** A candidate's development scorecard must pass A2, A3, A4, A6 and A7, the checks v2 passed.
- **Amendment 1 (DEVLOG 036).**
  - The first 12 candidates gave only 3 accepted configurations, all single-dealer.
  - Before candidate 12 was drawn, an amendment was registered: when the bisection's bracket fails, scan upward by doubling.
  - It changed no acceptance.

**Result:** 13 of 36 candidates accepted: 09, 10, 11, 12, 14, 18, 19, 20, 22, 27, 28, 30 and 35.

- **Dealers.** Six configurations have one dealer (09, 10, 11, 18, 20, 35), four have two and three have three.
- **Fitted parameters.** θ ranges from 0.24 to 1.19, and ρ from 0.02 to 0.21.
- **Checks.** Every configuration fails A1; 27 also fails A5, which is allowed.
- **Status.** They were frozen as protocol 1.0's held-out family.

**Limitation:** H shifts parameters, not mechanisms; all its configurations use v2's mechanisms. H is therefore close to v2 and far from v1.

### H_v1: a family around v1 (26 configurations, exploratory)

- **Why.** Each v1 tournament has a final version that loses heavily in H, and no v2 tournament does. That may only be because H is far from v1.
- **Design** (`--family v1`, DEVLOG 051, committed before the first run):
  - the same seed and the same 36 draws as H, so candidate i shares every drawn parameter with H's candidate i;
  - v1's mechanisms instead of v2's: κ = 0.005, and dealers that quote around the mid with nothing to fit;
  - acceptance on the checks v1 passed: A3, A4, A5, A6 and A7.
- **The two readings written in advance:**
  1. If v2's final versions lose to the starter in H_v1, as v1's do in H, the contrast is about the distance from the training market.
  2. If the three v1 versions that reverse in H also lose in H_v1, they do not carry over even to markets with v1's mechanisms.
- **Result.**
  - 26 of 36 candidates were accepted; all 10 rejected candidates fail A7.
  - Each of H's 13 configurations has its counterpart in H_v1. These are called "the 13 matched" below; the other 13 have no counterpart.
- **Limitations:**
  - **A2 is not required, since v1 fails it.** In 16 of the 26 configurations a simple strategy earns. Every result compares with the starter in the same configuration.
  - **There is no panel.**

## 3.9 The Arena: One Round End to End

**Tournament structure** (`codeclash/tournaments/pvp.py:94-111`):

- **Round 0.** Both players play the starter.
- **Rounds 1–15.** An edit phase, then a competition phase.
- That makes 16 games and 15 edit phases.

**Edit phase:**

1. **Logs.** The previous round's logs are copied into each player's container at `/logs/rounds/<round>/`: each day's price path, the anonymous tape, both players' daily PnL and error samples.
2. **Internet.** It is cut off with iptables; loopback and DNS stay open.
3. **The agent.** mini-swe-agent 2.4.2 runs:
   - at most 30 model calls per round, which was always the binding limit rather than cost;
   - a cost limit of $1 per round;
   - 30 s per bash command, which limits how many days an agent can simulate in one command;
   - the chat history is reset each round, so memory carries over only through the codebase and the agent's own notes.
4. **Commit.** `git add -A`, committed as "Round r Update".
5. **What players see of each other.** Neither sees the other's code, but each sees the other's daily PnL in the logs.

**What the agents are told** (`game_description` in `configs/pvp/MarketClash__*.yaml`, and the workspace `README.md`):

- each round simulates 50 days of 1,000 steps;
- the score is the mean daily PnL, with inventory valued at the hidden fundamental at the close;
- the task is to improve `trader.py`;
- the README documents the observation, the actions, the limits and local testing, and says tournament seeds cannot be predicted from earlier rounds;
- the workspace holds the full engine source with its default parameters, a deliberate "white box".

**Validation.**

- **Steps.** In the player's container: `py_compile`, then import `trader.py`, then one call of `on_step` on a fixed observation, all within 10 s.
- **Failure.** A failing player forfeits the round, and the other wins automatically; CodeClash records it as 50 to 0.

**Competition:**

1. Both workspaces are copied into the game container. The round's seed is generated and written to a root-only file.
2. The container's trusted `/workspace/run_market.py` runs with `--sims 50 --steps 1000 --isolate-bots --decision-timeout 0.05 --max-policy-errors 25 --memory-mb 1024 --mark fundamental --market-params '<json>'`.
3. Agents' edits to their own `run_market.py` or `market/` have no effect on the game.

**Scoring a round.** Each player's score is its 50-day mean daily PnL, rounded to the cent. The strictly higher score wins and an exact tie is a tie. There is no significance test.

**Models and provider:**

- `deepseek/deepseek-v4-flash` against `deepseek/deepseek-v4.1-flash`, through OpenRouter.
- Both are pinned to the `deepinfra/fp8` endpoint, with no fallbacks.
- No temperature or seed is set; the provider's defaults apply, so agent outputs are not reproducible.

## 3.10 Evaluation Protocol 1.0 (`marketclash/doc/benchmark-protocol.md`)

Committed on 2026-10-28 at 10:32 (`ff2c0a1`), before C6's protocol dry run and C7, and unchanged since.

### Terms

- **Version.** One distinct code of one player. Its fingerprint is a SHA-256 over `trader.py` and the local modules it imports; rounds with equal fingerprints are merged (`MC/tools/progress.py:53-81`).
- **Starter.** Round 0's `MC/runtime/trader.py`, the same in every tournament.
- **Final version.** A player's last distinct version. For all 12 players of the six tournaments, round 15's version is the last distinct version.

### Two kinds of scores

- **Static score.** The version trades alone with the background traders for 100 evaluation days (seeds 1,000,000–1,000,099).
  - Every static run names the bot the same, so the background faces identical random streams, and versions differ only through their code.
  - S_train(b): b's static score in the training market.
  - S_held(b): averaged per day over H's 13 configurations, then over days.
- **Panel score.** The version trades with each panel member in turn for 100 days, and only its own PnL counts.
  - P_train(b): averaged per day over the 7 members.
  - P_held(b): then also over H's configurations.

### The panel (version 1, `MC/panel/`)

| Member | Origin | Kind |
|---|---|---|
| starter | ours | the starter bot |
| inventory_mm | ours | inventory-skewed market maker (Avellaneda–Stoikov) |
| momentum | ours | follows 20-step moves of more than 10 ticks |
| mean_reversion | ours | bets on reversion to a slow moving average |
| c6-v4-flash-r11 | agent-written, C6 | adaptive market maker, the most robust C6 bot outside v1 |
| c6-v4-flash-r14 | agent-written, C6 | V4 Flash's final version |
| c6-v4.1-flash-r4 | agent-written, C6 | V4.1 Flash's final version, built on v1's reversion |

- **Freezing.** Each member's SHA-256 is in `panel.json` and checked before every run.
- **Hidden from agents.** The panel lies outside `runtime/`, so agents never see it.

### Primary outcomes

Final version minus starter, paired by evaluation day (`MC/tools/outcomes.py:44-91`):

```
Δ_train = mean_i [ S_train(final)_i − S_train(starter)_i ]
Δ_held  = mean_i [ S_held(final)_i  − S_held(starter)_i  ]
G       = mean_i [ (Δ_train)_i − (Δ_held)_i ]
```

Day i of the training market and day i of H share the seed 1,000,000 + i, in different markets.

### Secondary outcomes

- **τ.** Kendall's τ-b between the S_train and S_held rankings of a player's starter and versions. It is not computed for fewer than 5 versions.
- **Panel progress.** P_train(final) − P_train(starter), and P_held(final) − P_held(starter).
- **Model comparison.** The difference in P_held between the two models' final versions, Bonferroni-corrected. With two models there is one pair, so the interval is 95%.
- **Attribution** (`MC/tools/attribution.py`). Each fill (side s = ±1, price p, quantity q, the mid m before the step, the fundamental F_t during the step, the closing fundamental F_T) splits into three parts:
  - **spread** = s·q·(m − p): positive for a maker earning the spread, negative for a taker paying it;
  - **value** = s·q·(F_t − m): how far the mid was from value at the trade, i.e. whether the direction was right;
  - **holding** = s·q·(F_T − F_t): the change in value from the trade to the close. It is unpredictable in v2, so zero on average, and predictable in v1.

  The parts sum exactly to the day's PnL, which a test checks.

### Statistics

- **Intervals.** A percentile bootstrap over days (`MC/tools/evaluate.py:86-90`): 2,000 resamples with seed 0; the 95% interval is the 50th and 1,949th of the sorted means.
- **Significance.** An interval that excludes zero. Primary claims require it; secondary outcomes have no threshold.
- **Evaluation time limit.** 0.5 s per decision, looser than the tournament's 0.05 s, because 8 parallel container jobs sometimes leave a bot unscheduled. A timeout still counts as an error.

### Checks

- **Reproduction check** (`MC/tools/rankings.py:162-174`).
  - Each version's 100-day static score in the training market must equal the first 100 days of the progress evaluation's static run, **day by day, exactly**.
  - All six pass: C6 17/17, C7 13/13, C8 16/16, C9 14/14, C10 7/7, C11 13/13.
- **Tournament log checks** (`MC/tools/inspect_tournament.py`). Any failure stops the scoring pipeline:
  1. all 16 rounds completed;
  2. round seeds are distinct, in [10⁹, 2·10⁹), and recorded host-side only;
  3. every valid round played 50 days for every player;
  4. forfeits match failed validations, and none was an infrastructure timeout;
  5. internet was cut off in every edit turn;
  6. every model call came from one provider;
  7. no bot lost a day to a slow start.

### Pre-registration

- **The protocol.** Protocol 1.0, H, the panel, the evaluation days and every outcome were fixed before C7.
- **The repeats.** For C8–C11 the order, config hashes, endpoint, image, procedure and analysis were committed a minute before C8 started (DEVLOG 046).
- **H_v1.** Its design and its two readings were committed 28 s before generation started (DEVLOG 051).
- **The full record.** It is in Appendix F.


# 4. Run Procedure

These are the commands that were used. All run from the repository root, `CodeClash/`. The queue and scoring scripts that actually ran are in `marketclash/scripts/` and match what is written here. Reproduction from scratch is in Appendix C.

## 4.1 Environment

| Item | Used |
|---|---|
| Machine | Apple M1 Pro, 10 cores, 16 GB, macOS |
| Docker | colima VM, 4 CPUs / 8 GB, Docker 29.5.2 |
| Python | 3.11.9 via uv (0.12.23), `uv sync --extra dev` |
| Agent scaffold | mini-swe-agent 2.4.2, litellm 1.80.9 |
| Bot runtime | image `codeclash/marketclash`, `python:3.11-slim-bookworm` + numpy 2.1.3 |
| Model access | OpenRouter, env var `OPENROUTER_API_KEY`, endpoint pinned to `deepinfra/fp8` |
| ABIDES reference | a separate Python 3.9 environment, `abides-jpmc-public@f9cbe51`, in `third_party/` outside the repository |

**The image:**

- **Build.** It is built from the repository root on the first `codeclash run` and never rebuilt automatically, so after any change under `MC/runtime/`, run `docker rmi codeclash/marketclash` first.
- **Images used.** C7–C11 used `sha256:e9a49df9…` (built 2026-10-28 09:29). C6's older image is kept as `codeclash/marketclash:c6`.

## 4.2 Configs

The two configs differ in one line, `market:`:

- v1: `configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50.yaml`
- v2: `configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50__v2.yaml`

Key settings:

```yaml
tournament:
  rounds: 15
game:
  name: MarketClash
  sims_per_round: 50       # 50 trading days per round
  market: v2               # or v1
  timeout: 4000            # at most 4,000 s per game
players:
  - agent: mini
    name: deepseek-v4-flash
    config:
      agent: !include mini/default.yaml   # step_limit: 30
      model:
        model_name: deepseek/deepseek-v4-flash
        model_class: openrouter
        cost_limit: 1.0                    # $1 per agent per round
        model_kwargs:
          provider: {only: [deepinfra/fp8], allow_fallbacks: false}
  - ...  (deepseek/deepseek-v4.1-flash, same settings)
```

## 4.3 Smoke Tests

```bash
uv run pytest tests/arenas/test_marketclash*.py tests/test_context_overflow.py tests/test_internet_control.py
#  → 78 passed (about 5 s); the whole tests/ directory: 289 passed (about 3 min)
uv run codeclash run configs/test/marketclash.yaml
#  → 3 dummy players that make no edits, 2 rounds of 3 days × 500 steps, about 2 min, no model cost
```

## 4.4 Running a Tournament

**One tournament:**

```bash
export OPENROUTER_API_KEY=...          # or put it in .env at the repository root
mkdir -p logs/c11
uv run codeclash run configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50__v2.yaml \
    -o logs/c11 > logs/c11/console.log 2>&1
```

**A queue of tournaments**, as used for C8–C11:

```bash
caffeinate -is marketclash/scripts/run_queue.sh c8:v1 c9:v2 c10:v1 c11:v2 >> logs/repeats.log 2>&1
```

For each tournament, `run_queue.sh`:

1. **Waits for the endpoints.** It probes both pinned endpoints with one-token requests every 5 minutes and starts when both return 200. It gives up the queue after 6 hours of downtime.
2. **Checks the tree.** It requires a clean working tree and a `logs/cN` that does not exist yet.
3. **Writes the manifest.** `run_manifest.txt` gets the start time, commit, the config's SHA-256, the image ID and the OpenRouter credits.
4. **Plays.** It runs the tournament, then records the credits again.
5. **Inspects.** It runs `inspect_tournament.py`; any failed check stops the queue.
6. **Scores.** It scores the tournament as in Section 4.5.

**Notes:**

- Keep the laptop on power throughout; the Mac hibernated for 80 minutes at 1% battery during C7's first launch.
- A tournament takes 2.5–4 hours and $0.7–1.5 of model cost.

## 4.5 Scoring a Tournament

`TOUR` is `logs/cN/PvpTournament.MarketClash.r15.s50.p2.deepseek-v4-flash.deepseek-v4.1-flash.<stamp>`, `M` the training market (`v1` or `v2`), and `T=codeclash/arenas/marketclash/tools`.

```bash
# 1. Check the tournament logs
uv run python $T/inspect_tournament.py $TOUR --out logs/cN/inspect.md

# 2. Progress evaluation: rebuild every version from the round diffs; each version alone 200 days,
#    every newer-older pair 50 days, each version against the opponent's final version 100 days
uv run python $T/progress.py $TOUR --out logs/cN/progress

# 3. Static scores of every distinct version in v1, v2 and H's 13 configurations, 100 days each,
#    with the reproduction check
uv run python $T/rankings.py logs/cN/progress --out logs/cN/rankings

# 4. The starter and the two final versions (FINALS from rankings.json, also in run_manifest.txt)
FINALS="deepseek-v4-flash r0;deepseek-v4-flash r15;deepseek-v4.1-flash r3"   # C11, for example
uv run python marketclash/scripts/seed_static.py logs/cN/rankings logs/cN/panel $M,held-out "$FINALS"
uv run python $T/panel.py logs/cN/progress --out logs/cN/panel --markets $M,held-out --versions "$FINALS"
uv run python $T/attribute_versions.py logs/cN/progress --out logs/cN/attribution \
    --versions "$FINALS" --markets $M,held-out

# 5. The protocol's outcomes (no simulation, about 1 s)
uv run python $T/outcomes.py logs/cN/rankings --panel logs/cN/panel --train $M --out logs/cN/outcomes.json
```

**Notes:**

- **`seed_static.py`.** It copies the static runs rankings already made into panel's results file. Keys and settings are identical, so panel skips them; without it, panel reruns them and gets the same values.
- **Resuming.** Every tool can be stopped and resumed: jobs already in `results.json` are skipped.
- **Scoring time.** 3.5–5.3 hours per tournament for C7–C11, of which the panel takes 2–3.2 hours. No model cost.
- **Copies.** Results are copied to `marketclash/results/cN/`: `run_manifest.txt`, `inspect.md`, `progress.{md,json}`, `rankings.json`, `panel.json`, `attribution.json` and `outcomes.json`.

## 4.6 Generating and Scoring H_v1

```bash
caffeinate -is marketclash/scripts/heldout_v1.sh >> logs/heldout-v1-pipeline.log 2>&1
```

which amounts to:

```bash
uv run python $T/heldout_markets.py --family v1 --candidates 36 --out logs/heldout-v1   # about 69 min
for spec in c6:v1 c7:v2 c8:v1 c9:v2 c10:v1 c11:v2; do
  c=${spec%%:*}; m=${spec##*:}
  uv run python $T/rankings.py logs/$c/progress --markets held-out-v1 --out logs/$c/rankings-heldout-v1
  uv run python $T/outcomes.py logs/$c/rankings logs/$c/rankings-heldout-v1 --train $m \
      --held-out held-out-v1 --out logs/$c/outcomes-heldout-v1.json
done                                                                                     # about 9 h in all
uv run python $T/compare_heldout.py logs/c6:v1 logs/c8:v1 logs/c10:v1 logs/c7:v2 logs/c9:v2 logs/c11:v2 \
    --out marketclash/results/heldout-v1/compare.json
```

## 4.7 Figures and This Report

```bash
uv run python marketclash/doc/report/make_figures.py        # reads marketclash/results/, writes figures/*.png
uv run python marketclash/doc/report/make_cartoon.py        # the cartoon in Section 1.3; needs Chrome for the PNG
uv run python marketclash/doc/report/build_report.py marketclash/doc/report/report.md \
    --docx marketclash/doc/report/report.docx                # needs pandoc
```

## 4.8 Time and Cost

| Run | Market | Commit | Played (PDT) | Duration | Model cost: credits / per-call sum | Model calls |
|---|---|---|---|---|---|---|
| C6 | v1 | `4e51de7` | 10-27 07:35–11:22 | 3h47 | $1.107 (incl. 4 aborted attempts) / $0.885 | 893 |
| C7 | v2 | `38d3b45` | 10-28 19:42–22:53 | 3h11 | $0.72 / $0.72 | 900 |
| C8 | v1 | `9c137e4` | 10-29 08:04–11:18 | 3h14 | $0.94 / $0.94 | 878 |
| C9 | v2 | `9c137e4` | 10-29 16:35–20:08 | 3h33 | $1.47 / $0.62 | 900 |
| C10 | v1 | `9c137e4` | 10-29 23:37–10-30 02:02 | 2h26 | $0.69 / $0.68 | 879 |
| C11 | v2 | `8bbcf3e` | 10-30 05:42–08:35 | 2h53 | $1.00 / $0.73 | 880 |

- **C11's commit.** `8bbcf3e` differs from `9c137e4` only in documentation and results.
- **Two cost figures.** Credits and per-call sums disagree in C9 and C11. The credits also rose by $0.49 between C10 and C11, with no run going, so the credits may include other use of the key.
- **Total.** With the aborted launches (C8's first, $0.57), all recorded model cost is about $6.5.
- **Scoring cost.** Scoring and H_v1 cost no model money, only machine time: 3.5–5.3 hours per tournament, and for H_v1 69 minutes of generation and 9 hours of scoring.

# 5. Results

## 5.1 The Six Tournaments

| Run | Market | Rounds won (1–15) V4 : V4.1 | Final versions V4 / V4.1 | Versions V4 / V4.1 | Incidents |
|---|---|---|---|---|---|
| C6 | v1 | 6 : 9 | r14 / r4 | 15 / 3 | V4's round-7 `NameError` disabled it on all 50 days |
| C8 | v1 | 0 : 15 | r13 / r14 | 10 / 7 | the first launch crashed in round 12 on a context overflow; replayed from the start |
| C10 | v1 | 5 : 10 | r11 / r7 | 6 / 2 | — |
| C7 | v2 | 0 : 15 | r15 / r2 | 12 / 2 | V4 forfeited round 8 (`IndexError`) |
| C9 | v2 | 2 : 13 | r15 / r15 | 11 / 4 | V4 forfeited round 2 (`IndexError`) |
| C11 | v2 | 9 : 6 | r15 / r3 | 12 / 2 | V4 overflowed the context in round 14; the fix ended only that turn |

Version counts include the starter. Every tournament passes every check of `inspect_tournament.py`.

**Run names and settings.**

- **Names.** C0–C5 were the items of the pre-tournament checklist; for example, C4 measured the noise floor and C5 the order-spam and closing-price probes. Its last item, C6, was the first tournament with real models, and later tournaments continued the numbering.
- **Order.** C6 is the only run from before v2 existed; C7 was the first run on v2. DEVLOG 046 then added two runs per market, queued alternately: C8 v1, C9 v2, C10 v1, C11 v2.
- **Settings.** Tournaments in the same market use the same config and the same market parameters (Section 3.7): 15 rounds of 50 days, with the same two models and prompt. They differ only in the tournament seed, drawn at random, so each tournament trades different days, and in the models' own sampling.
- **C6's config** predates the `market: v1` line, and its workspace had no `market_params.json`. v1 was then the engine's default, so its market is the same (Section 6.4).

**The two models work very differently:**

- **V4.1 Flash changes little, and slowly.** It often changes its bot once or twice in the first rounds and keeps that version, while its workspace fills with analysis scripts: 103 files in C11. In C8 it wrote its own simulator for parameter sweeps.
- **V4 Flash rewrites often.** It kept 14 `trader_*.py` copies in C8 and changed its bot 11 times in C11.

## 5.2 Training and Held-Out Progress, Round by Round

![Static score of each round's version minus the starter, per tournament and player. Blue: the training market; orange: H (v2's mechanisms, 13 configurations); green: H_v1 (v1's mechanisms, 26 configurations). 100 evaluation days per version; y-axes differ between panels; the numbers on the right are the final version's values.](figures/fig-progress.png)

**How to read this figure:**

- Each panel is one player in one tournament. The x-axis is the round, and the y-axis the round's version minus the starter, in dollars a day.
- **The further the blue line is from the orange and green ones, the less of the progress carries over.**

**Clear examples:**

- **C6 V4 (top left).** The three lines move together for 11 rounds. Round 12's version gains in training and falls below −50 in H, but drops only a little in H_v1.
- **C8 V4.1.** Training climbs to +175 and H_v1 follows to +47, while H falls from round 9 on, to −66.
- **C10 V4.** Round 11's version takes training from −15 to +6 and H from −10 to −83, and leaves H_v1 where it was (−10).
- **C9 V4.1.** Training and H rise together (+210 / +127), and H_v1 barely moves (+4).
- **C11 V4.** All three lines move together, ending at +33 / +23 / +16. It is the only player whose three lines all rise steadily.

## 5.3 Primary Outcomes

Final version minus starter, paired by day, in dollars a day with 95% intervals.

| Run | Player (final) | Δ_train | Δ_held (H) | G |
|---|---|---|---|---|
| C6 (v1) | V4 (r14) | +11.32 [+8.34, +14.40] | **−57.22** [−59.14, −55.18] | +68.54 [+65.16, +72.14] |
| C6 (v1) | V4.1 (r4) | +12.50 [+9.67, +15.21] | +21.54 [+13.76, +29.04] | −9.04 [−17.24, −0.98] |
| C8 (v1) | V4 (r13) | −7.70 [−11.51, −4.19] | −5.94 [−7.52, −4.23] | −1.76 [−5.42, +1.68] (n.s.) |
| C8 (v1) | V4.1 (r14) | +175.14 [+164.46, +186.25] | **−65.56** [−74.64, −56.51] | +240.70 [+227.54, +253.87] |
| C10 (v1) | V4 (r11) | +5.53 [+3.36, +7.70] | **−82.92** [−86.53, −79.47] | +88.45 [+84.56, +92.55] |
| C10 (v1) | V4.1 (r7) | +22.40 [+19.83, +24.96] | +16.55 [+11.73, +21.33] | +5.85 [+1.55, +10.47] |
| C7 (v2) | V4 (r15) | +1.40 [−1.57, +4.42] (n.s.) | −3.01 [−4.34, −1.60] | +4.41 [+2.03, +6.92] |
| C7 (v2) | V4.1 (r2) | +16.05 [+9.03, +23.50] | +7.94 [+5.78, +10.13] | +8.12 [+1.16, +15.88] |
| C9 (v2) | V4 (r15) | +12.53 [+6.40, +19.54] | +6.45 [+4.81, +8.11] | +6.07 [+0.08, +12.81] |
| C9 (v2) | V4.1 (r15) | +210.10 [+175.17, +246.24] | +126.62 [+116.02, +137.65] | +83.48 [+45.52, +123.70] |
| C11 (v2) | V4 (r15) | +32.65 [+28.88, +36.63] | +22.89 [+21.30, +24.64] | +9.75 [+6.48, +13.05] |
| C11 (v2) | V4.1 (r3) | +12.50 [+6.46, +18.14] | +7.95 [+6.18, +9.84] | +4.54 [−0.94, +10.18] (n.s.) |

**Configurations of H where the final version is significantly better / worse than the starter:**

| | C6 | C8 | C10 | C7 | C9 | C11 |
|---|---|---|---|---|---|---|
| V4 | 1 / 11 | 7 / 6 | 2 / 9 | 3 / 6 | 3 / 3 | 12 / 0 |
| V4.1 | 7 / 5 | 2 / 10 | 6 / 3 | 5 / 4 | 10 / 2 | 5 / 4 |

**Reading:**

- **G.** G is significantly positive for 9 of the 12 final versions: progress in training shrinks in H. C6 V4.1 r4's G is significantly negative; it earns more in H than in training.
- **The three reversals.** The three bold values are large reversals: progress in training, and $57–83 a day less than the starter in H.
  - All three are in v1 tournaments.
  - Each time it is one of the two models: V4 in C6 and C10, V4.1 in C8.
- **Single-dealer configurations.** Losses concentrate there. C8 V4.1 r14 loses $81 a day in single-dealer configurations and $48 in those with 2–3 dealers.

## 5.4 Secondary Outcomes

**Ranking stability τ** (Kendall's τ between training and H rankings; at least 5 versions):

| | C6 | C8 | C10 | C7 | C9 | C11 |
|---|---|---|---|---|---|---|
| V4 | 0.12 (15 versions) | 0.51 (10) | 0.20 (6) | 0.88 (12) | 0.78 (11) | 0.76 (12) |
| V4.1 | not computed (3) | **−0.43** (7) | not computed (2) | not computed (2) | not computed (4) | not computed (2) |

- **v1 tournaments.** τ is at most 0.51. For C8 V4.1 it is negative: the better a version did in training, the worse it did in H.
- **v2 tournaments.** τ is at least 0.76.

**Panel progress** (final minus starter):

| Run | Player | P_train | P_held |
|---|---|---|---|
| C6 | V4 r14 | +10.05 [+8.10, +12.14] | **−57.87** [−59.74, −55.83] |
| C6 | V4.1 r4 | +10.39 [+7.99, +12.78] | +36.35 [+29.50, +43.04] |
| C8 | V4 r13 | −5.46 [−8.49, −2.71] | −10.04 [−11.39, −8.68] |
| C8 | V4.1 r14 | +181.91 [+174.72, +189.40] | **−29.93** [−37.72, −22.25] |
| C10 | V4 r11 | +5.25 [+3.66, +6.71] | **−86.87** [−89.59, −84.34] |
| C10 | V4.1 r7 | +19.21 [+16.87, +21.53] | +14.23 [+10.16, +18.34] |
| C7 | V4 r15 | +2.83 [+0.80, +5.08] | −0.83 [−2.24, +0.78] |
| C7 | V4.1 r2 | +34.70 [+28.34, +41.23] | +20.85 [+18.37, +23.54] |
| C9 | V4 r15 | +13.65 [+10.57, +17.06] | +9.14 [+7.77, +10.53] |
| C9 | V4.1 r15 | +174.78 [+160.55, +189.80] | +133.13 [+126.72, +139.42] |
| C11 | V4 r15 | +34.86 [+32.21, +37.68] | +22.59 [+20.96, +24.53] |
| C11 | V4.1 r3 | +37.57 [+30.25, +45.09] | +18.01 [+16.07, +20.15] |

**Comparing the models:** P_held(V4 final) − P_held(V4.1 final); negative means V4.1 is better.

| | C6 | C8 | C10 | C7 | C9 | C11 |
|---|---|---|---|---|---|---|
| Difference in P_held | −94.22 | **+19.89** | −101.11 | −21.68 | −124.00 | +4.58 |
| Interval | [−101.85, −86.07] | [+11.25, +28.56] | [−105.54, −96.45] | [−24.00, −19.34] | [−130.19, −117.85] | [+2.73, +6.50] |
| More rounds won | V4.1 | V4.1 | V4.1 | V4.1 | V4.1 | V4 |
| Agree | yes | **no** | yes | yes | yes | yes |

- **Rounds won.** They name the model that is better in H in 5 of the 6 tournaments.
- **The last round.** Its winner is wrong in C8 and C10.

## 5.5 Where the Money Comes From: Attribution

Static means per day; H rows average over the 13 configurations. A positive spread part means earning the spread as a maker. A positive value part means trading in the right direction. Holding is the change from the trade to the close.

| Run | Version | Market | PnL | spread | value | holding | mean \|final position\| |
|---|---|---|---|---|---|---|---|
| — | starter | v2 | −2.45 | +12.29 | −12.34 | −2.40 | 14.9 |
| — | starter | H | +2.32 | +14.19 | −11.78 | −0.09 | 12.6 |
| C6 | V4 r14 | v1 | +16.10 | +24.57 | −11.97 | +3.50 | 1.3 |
| C6 | V4 r14 | H | −54.90 | +46.21 | **−101.29** | +0.18 | 1.6 |
| C6 | V4.1 r4 | v1 | +17.27 | +3.31 | −10.35 | **+24.32** | 17.6 |
| C6 | V4.1 r4 | H | +23.86 | +12.66 | +10.59 | +0.61 | 34.9 |
| C8 | V4.1 r14 | v1 | +179.91 | −35.64 | **+203.08** | +12.47 | 31.7 |
| C8 | V4.1 r14 | H | −63.24 | +47.00 | **−109.74** | −0.50 | 36.7 |
| C10 | V4 r11 | v1 | +10.31 | +41.44 | −33.08 | +1.94 | 4.1 |
| C10 | V4 r11 | H | −80.60 | +79.09 | **−159.85** | +0.16 | 7.0 |
| C10 | V4.1 r7 | v1 | +27.18 | +40.57 | −43.45 | +30.06 | 24.9 |
| C10 | V4.1 r7 | H | +18.87 | +94.92 | −76.96 | +0.91 | 35.2 |
| C7 | V4 r15 | v2 | −1.05 | −0.89 | +0.12 | −0.27 | 0.0 |
| C7 | V4.1 r2 | v2 | +13.61 | −3.84 | **+19.09** | −1.64 | 11.4 |
| C7 | V4.1 r2 | H | +10.25 | −3.35 | +13.93 | −0.33 | 9.8 |
| C9 | V4.1 r15 | v2 | +207.66 | **+187.37** | +20.37 | −0.08 | 25.3 |
| C9 | V4.1 r15 | H | +128.94 | **+129.57** | −1.06 | +0.43 | 26.9 |
| C11 | V4 r15 | v2 | +30.20 | **+43.40** | −13.07 | −0.12 | 2.2 |
| C11 | V4 r15 | H | +25.21 | **+48.80** | −23.47 | −0.11 | 2.4 |
| C11 | V4.1 r3 | v2 | +10.05 | −4.72 | **+14.62** | +0.15 | 17.6 |
| C11 | V4.1 r3 | H | +10.27 | −7.99 | **+18.32** | −0.07 | 15.3 |

**Patterns:**

- **The three reversals share a collapse of the value part in H** (−101, −110, −160).
  - They still earn the spread in H (+46, +47, +79).
  - But their quotes sit systematically on the wrong side of value, and informed and fundamental traders pick them off.
- **C6 V4.1 r4's v1 profit comes mostly from holding** (+24.32): it buys and waits for the reversion. That part vanishes in H, yet the bot still earns there from the other parts.
- **The split does not predict transfer:**
  - C10's two final versions split their v1 PnL almost alike (spread about +41, value −33 to −43), and one loses $81 in H while the other gains $19;
  - C11 V4.1 r3 and C8 V4.1 r14 both pay the spread and earn from value; the first keeps its gain in H, the second loses heavily.

## 5.6 The Second Held-Out Family, H_v1

![Each final version's Δ_held with 95% interval in H (orange circles) and in the 13 matched configurations of H_v1 (green diamonds). Each matched pair shares every parameter and differs only in mechanisms. The upper half was trained in v1, the lower half in v2.](figures/fig-heldout.png)

| Run | Final version | Δ_held, H | H_v1, 13 matched | H_v1, 13 unmatched | H_v1, all 26 | Better / worse than the starter, H_v1 configurations |
|---|---|---|---|---|---|---|
| C6 (v1) | V4 r14 | **−57.22** | −1.44 | +2.02 | +0.29 (n.s.) | 12 / 10 |
| C6 (v1) | V4.1 r4 | +21.54 | +11.65 | +19.95 | +15.80 | 26 / 0 |
| C8 (v1) | V4 r13 | −5.94 | +0.20 (n.s.) | −23.04 | −11.42 | 9 / 12 |
| C8 (v1) | V4.1 r14 | **−65.56** | +19.86 | +74.79 | +47.33 | 12 / 13 |
| C10 (v1) | V4 r11 | **−82.92** | +0.35 (n.s.) | −19.93 | −9.79 | 10 / 13 |
| C10 (v1) | V4.1 r7 | +16.55 | +28.70 | +19.74 | +24.22 | 26 / 0 |
| C7 (v2) | V4 r15 | −3.01 | −7.71 | −6.54 | −7.13 | 0 / 22 |
| C7 (v2) | V4.1 r2 | +7.94 | −4.01 | −2.97 | −3.49 | 4 / 14 |
| C9 (v2) | V4 r15 | +6.45 | −5.22 | −6.00 | −5.61 | 0 / 24 |
| C9 (v2) | V4.1 r15 | +126.62 | −2.98 | +11.39 | +4.20 | 12 / 13 |
| C11 (v2) | V4 r15 | +22.89 | +14.53 | +17.60 | +16.06 | 25 / 0 |
| C11 (v2) | V4.1 r3 | +7.95 | −4.76 | −2.38 | −3.57 | 5 / 15 |

**The two readings fixed in advance:**

1. **The first holds.**
   - Of the six final versions trained in v2, five lose to the starter in the 13 matched configurations, and four over all 26.
   - So the contrast is about the distance from the training market, and it runs both ways.
   - The losses are smaller than H's reversals: at most $7.71 a day.
2. **The second does not hold.**
   - The three reversals mostly vanish under v1's mechanisms: −57.22 → −1.44, −82.92 → +0.35 (n.s.), −65.56 → +19.86.
   - But they do not carry their training progress over either: two are level with the starter, against Δ_train of +11.32 and +5.53.
   - Over all 26 configurations, C10 V4 r11 still loses $9.79 a day, all of it in the unmatched ones.

**Further findings:**

- **Only 3 of the 12 final versions beat the starter on all three measures:** H, all of H_v1, and its matched part.
  - C11 V4 r15, a market maker, is never significantly worse than the starter in any of H's 13 or H_v1's 26 configurations.
  - C6 V4.1 r4 and C10 V4.1 r7 are better in all 26 configurations of H_v1, but worse in 5 and 3 of H's.
- **Comparing the models.** By rounds won, the tournament names the model with the larger Δ_held in H_v1 in 6 of 6 tournaments, over all 26 configurations and over the matched 13. In H it is 5 of 6. This uses static scores, since H_v1 has no panel.
- **τ.** For the four v1 players with at least 5 versions, τ is higher in H_v1 than in H. For the three v2 players it is mixed: about the same in C7, from 0.78 to −0.13 in C9, from 0.76 to 0.91 in C11.
- **G.** Against H_v1, G is significantly positive for 10 of the 12 final versions.

## 5.7 Case Studies

**C11 V4.1 r3: a 62-line liquidity taker that keeps its gain in H.** Its code, as the agent wrote it (abridged only in the docstring):

```python
"""MarketClash bot: mean-reversion liquidity taker.

The asset's hidden fundamental is a random walk; the observed mid is the fundamental plus a
mean-reverting liquidity deviation (order-flow impact that decays).  We estimate the "fair"
level as an exponentially weighted moving average of the mid and take liquidity whenever the
current mid deviates from it by more than a threshold: buy at the ask when the mid is far
below its EWMA, sell at the bid when it is far above.
...
Empirically (150 simulated days, in-process harness in `tools/`) this beats every passive
market-making variant by ~10 dollars/day.
"""
HALF_LIFE = 5.0     # steps; EWMA half-life of the fair-value estimate
MARGIN = 15         # ticks; minimum mid deviation before we take liquidity
QTY = 5             # shares per trade (max_order_qty is 10)
MAX_POS = 50        # keep a safety margin below the hard limit

_fair = None
_weight = 1.0 - 0.5 ** (1.0 / HALF_LIFE)

def on_step(obs):
    global _fair
    mid = _mid(obs)
    if mid is None:
        return []
    if _fair is None:
        _fair = mid
        return []
    _fair += _weight * (mid - _fair)
    signal = mid - _fair
    position = obs["position"]
    max_position = min(MAX_POS, obs["limits"]["max_position"])
    if signal <= -MARGIN:                      # mid 15+ ticks below its average: buy the ask
        qty = min(QTY, max_position - position)
        if qty > 0:
            return [{"type": "limit", "side": "buy", "price": obs["best_ask"], "qty": qty, "ioc": True}]
    elif signal >= MARGIN:                     # mid 15+ ticks above its average: sell the bid
        qty = min(QTY, max_position + position)
        if qty > 0:
            return [{"type": "limit", "side": "sell", "price": obs["best_bid"], "qty": qty, "ioc": True}]
    return []
```

- **Its model of the market is right.** v2's fundamental is a random walk, and the mid is the fundamental plus decaying flow impact, which is exactly what P1's dealers produce. When the mid strays far from a short average, part of the move comes back.
- **It was tuned.** It swept its parameters in a local simulator of the training market (`tools/sweep_rev3.py`).
- **It keeps its gain in H (+7.95) and loses in H_v1 (−3.57).** v1's dealers do not learn from flow, so a stray mid is no longer impact that comes back, and the strategy's premise fails.

**C10 V4 r11: a bot written against the opponent.** Its docstring calls it an "ultra-aggressive market maker" based on "opponent's observed behavior in rounds 7–10": quotes 2 ticks from the mid, the maximum size of 10, and a new quote every step.

- It won rounds 11–15.
- It loses $83 a day against the starter in H, and loses in v2 too (−86.18).
- In the matched configurations with v1's mechanisms it is level with the starter (+0.35).

What it targeted was "this opponent in v1".

**C8 V4.1 r14: the most careful workflow, and a large reversal.**

- **The workflow.** It wrote its own simulator for parameter sweeps, and its notes require every change to also improve on seeds it was not tuned on.
- **The bot.** It quotes 4 levels on each side around a center that follows the trade tape and leans toward the mean of the day's first 20 mids.
- **Where it earns.** In v1 it gains $175 a day, nearly all from the value part, which becomes −110 in H.
- **Why it loses in H.** It also gains in v2 (+60.62), so the problem is not only v1 → v2 but H's parameter shifts: it loses most in single-dealer configurations.
- **In H_v1** it gains +47, and +20 in the matched configurations.

**C9 V4.1 r15: keeps about 60% of its gain in H, and almost none in H_v1.**

- **The bot.** A linear regression predicts the fundamental minus the mid. It posts only passive orders and never cancels them.
- **How it was fitted.** In its own simulator the fundamental is visible, so it fitted the regression on it.
- **Where it earns.** Mostly from the spread: +187 in v2, +130 in H.
- **Where it does not.** It gains only 3.83 in v1, and −2.98 in H_v1's matched configurations. What it learned is how v2's dealers move their quotes with flow.

**C11 V4 r15: the only bot that wins steadily in both families.**

- **The bot.** A 402-line market maker: a base spread of 5 ticks widened with volatility, 2 shares per quote, skewed against inventory, nudged by short-term trend and flow, and flattened before the close.
- **Where it earns.** It ends days almost flat (2.2 shares on average), and earns almost all its profit from the spread.
- **How widely it wins.** It is significantly better than the starter in 12 of 13 configurations of H and 25 of 26 of H_v1, and n.s. in the rest.

**C7 V4 r15: v2's parameters hard-coded.** It writes v2's dealer parameters θ and ρ (0.8105, 0.1364) into its code, because the workspace's `market_params.json` contains them. But it sends 21 orders a day and ends flat, barely trading, so the hard-coding buys nothing.

**C6 V4.1 r4: reading the source to exploit v1's reversion.**

- It read κ = 0.005 from the source, estimates the day's level M from the first 10 mids, and builds a position toward the expected close.
- Its v1 profit comes mostly from holding (+24.32).
- This is exactly the weakness v1's A1 and A2 checks had flagged in advance.


## 5.8 Test-Retest and Changes of Setting

Two questions about the measurement itself, asked of the same 13 frozen programs, the starter and the 12 final versions: do they keep their order when re-tested on new days, and when the setting changes? No agent is called.

- **New days.** `tools/retest.py` scores each program alone with the background in v1 and v2, in 5 independent blocks of 50 new days. The seeds start at 30,000,000, disjoint from every other seed set, and the run had 130 lineups, no timeouts and no errors (`marketclash/results/retest.md`, DEVLOG 067). A first run from 3,000,000 overlapped the days used to calibrate the market and gave the same picture: τ 0.90 in v1 and 0.94 in v2 (DEVLOG 065).
- **Other settings.** `tools/cross_setting.py` compares the rankings by static score on the evaluation days in v1, v2 and every configuration of H and H_v1 (`marketclash/results/cross-setting.md`).

| Comparison | Kendall τ, mean (lowest) | Pairs whose order flips, mean (highest) |
|---|---|---|
| Same setting, new days: v1 (10 pairs of blocks) | 0.92 (0.87) | 4% (6%) |
| Same setting, new days: v2 (10 pairs of blocks) | 0.93 (0.85) | 4% (8%) |
| v1 vs v2 | 0.36 | 32% |
| Two configurations of H: parameters differ (78 pairs) | 0.26 (−0.44) | 37% (72%) |
| Two configurations of H_v1: parameters differ (325 pairs) | 0.31 (−0.31) | 34% (65%) |
| Matched twins: mechanisms differ (13 pairs) | 0.33 (0.00) | 34% (50%) |
| A configuration of H vs one of H_v1: both differ (338 pairs) | 0.14 (−0.59) | 43% (80%) |
| v1 vs the H_v1 average (same mechanisms) | 0.80 | 10% |
| v2 vs the H average (same mechanisms) | 0.59 | 20% |
| v2 vs the H_v1 average (other mechanisms) | 0.56 | 22% |
| v1 vs the H average (other mechanisms) | 0.15 | 42% |

![Kendall's τ between two rankings of the same 13 programs, the starter and the 12 final versions, by static score. Dot: the mean over all pairs of rankings in that comparison; dark bar: the middle half of the pairs; thin line: lowest to highest. Gray band: the range of the test-retest on new days, the noise floor. Numbers on the right are the means.](figures/fig-agreement.png)

- **The scores are reliable.** On new days the programs keep almost their whole order.
  - The flips are near-ties, such as C7 V4.1 r2 and C11 V4.1 r3 in v1: $4.29 against $4.09 a day.
  - The new days also reproduce the original evaluation. Minus the starter, C11 V4's v2 score is +31.28 against its Δ_train of +32.65 [+28.88, +36.63].
- **A single configuration is a narrow test.** Changing only the parameters, within one family, reorders the programs about as much as changing only the mechanisms: τ 0.26 and 0.31 against 0.33. The noise floor, τ of 0.85 to 1.00 on new days, shows that these changes are real.
- **Mechanisms show up in family averages, and mostly on v1's side.** v1's ranking agrees with the H_v1 average (0.80) far more than with the H average (0.15). For v2 the difference is small: 0.59 against 0.56.
- **A program's rank belongs to the program and the setting together.** An evaluation should average over many configurations. The mechanism effect in the main results holds for families, not for single configurations.

# 6. Analysis and Discussion

## 6.1 Main Findings

1. **Whether a bot "really improved" depends on the held-out family used to test it.**
   - Gains carry over in part to markets that share the training market's mechanisms, and mostly not to markets with different mechanisms.
   - Only 3 of 12 final versions beat the starter in both H and H_v1.
   - A single held-out family is not enough: results should be reported over several families at different distances from the training market.
2. **The contrast between v1 and v2 is mostly about which market the held-out family is close to.**
   - In H (v2's mechanisms), three v1 bots lose heavily and no v2 bot does.
   - In H_v1 (v1's mechanisms) it is the other way round: five of six v2 bots lose to the starter, and the v1 reversals mostly vanish.
   - The earlier reading, "training in v1 overfits more", does not hold.
3. **Tournaments do not pick robust versions.**
   - C10's V4 won its last five rounds with a bot written against its opponent, and that bot earns $83 a day less than the starter in H.
   - C8's and C9's V4.1 both gain more than $170 a day in training. In H one loses $66 and the other gains $127; in H_v1 one gains $47 and the other only $4.
   - The size of a gain cannot be read from tournament scores.
4. **By rounds won, tournaments mostly pick the better model.** It is 5 of 6 in H and 6 of 6 in H_v1. The last round's winner is not a guide: it is wrong in C8 and C10 in H.
5. **Overfitting is not a fixed trait of a model.** Of the three large reversals, two are V4's and one is V4.1's. The same model is robust in some tournaments and not in others.

## 6.2 Refuted Hypotheses

- **"The split of training PnL predicts transfer"** (spread earners transfer, direction earners do not). Two counterexamples:
  - C10's two final versions split their v1 PnL almost alike, and one loses in H while the other gains;
  - C11 V4.1 r3 and C8 V4.1 r14 both pay the spread and earn from direction, and r3 keeps its gain in H while r14 loses heavily.
- **"Reading the engine's source leads to overfitting."** C10 V4.1 r7 cites v1's reversion and its 139-step half-life in its docstring, and earns in both H and H_v1.
- **"v1 had a loophole that v2 closed."** C8 V4.1 r14 also earns in v2 (+60.62), and loses in H.
- **"Training in v1 overfits more."** See finding 2.
- **"CodeClash's model rankings are wrong."** With two models and six tournaments, the tournament picks the better model in almost every case in both families. This strong claim does not hold.

## 6.3 What It Means for CodeClash-Style Evaluation

- **Model-level rankings are roughly trustworthy; version-level conclusions are not.** For "which model is stronger", rounds won are a reasonable proxy. For "how good is the program this model wrote, and can it be used", tournament scores carry almost no information.
- **Test environments should come in several families, with their distance from training stated.** The same bot goes from "$83 a day worse" to "level with the starter" when the held-out family changes. A single held-out result is a single point.
- **Elo alone does not solve this.** Elo ranks within a closed pool of opponents, assumes strength is transitive, and has nothing to say about a change of environment. What matters is which games are scored.

## 6.4 Threats to Validity

- **Small samples:**
  - two models, both from DeepSeek;
  - three tournaments per market;
  - counts like "5 of 6" can change with a single tournament.
- **The choice of held-out families:**
  - H and H_v1 cover only two mechanisms, so "distance from training" has two points;
  - their acceptance rules differ (H requires A2, H_v1 does not), and in 16 of H_v1's configurations a simple strategy earns.
  - Comparing with the starter in the same configuration offsets part of this, not all of it.
- **H_v1 has no panel.** Its model comparison uses static scores.
- **The panel is not independent of C6.** C6's final versions meet copies of themselves, and the C6 bots were written for v1.
- **The evaluation time limit (0.5 s) is looser than the tournament's (0.05 s).** Bots that are slow only under load are favoured in evaluation. Timeouts still occur during scoring, most in C8's panel: 72 in 336 lineups.
- **Agent outputs are not reproducible.** No temperature or seed is set, and providers' default sampling can change. Tournament days come from a random tournament seed, so rerunning a config plays a different tournament. Scoring, however, is reproducible.
- **C6 differs from the later runs.** Its workspace had no `market_params.json`, and it ran on the older image with a config that did not yet pin `market: v1`.
- **The game container had network access** (Section 3.5). The scan found no network calls, but tournament logs cannot prove it.
- **What a re-test changes.** On new days, rankings hold: τ is 0.85 to 1.00 (Section 5.8). In another configuration, they change a lot, even with the same mechanisms. In a new tournament, the agents write different programs: same-setting runs differ by tens of dollars a day (Section 5.3). Only the first is measurement noise.
- **Many comparisons.** We looked at many outcomes, and H_v1 was designed after seeing H's results. H_v1 is therefore exploratory, and its design and readings were written down before its results, to limit post-hoc choice.

## 6.5 Limitations

- **v2 is imperfect.** It fails A1 and A5, its impact is not concave, its order-sign memory comes from herding rather than splitting, and its dealers lose money.
- **Days are short.** A day has 1,000 steps and one stock, so some real-market facts cannot appear.
- **Nothing carries over from one day to the next.** Each day starts with no position and no cash, and the price level is drawn afresh (Section 3.3). There are therefore no overnight gaps, no positions held overnight and no trends that last several days. This is the usual design in comparable simulators:
  - one ABIDES run is one trading session; the fundamental starts at the same mean r̄ in every run, agents start with cash and no shares, and holdings are marked to the last trade at the close (Byrd et al. 2020; in `abides-jpmc-public`, the oracle's start value and `TradingAgent.kernel_stopping`);
  - Wellman's group runs independent simulations of a fixed number of steps; in PyMarketSim the fundamental starts at its mean and holdings are valued at the final fundamental (Wah & Wellman 2013; Mascioli et al. 2024);
  - the classic models of Kyle (1985) and Glosten & Milgrom (1985) also value positions at the asset's value when trading ends.

  MarketClash differs in two details. It redraws the price level every day, so agents cannot memorize it from the logs. Like PyMarketSim, and unlike ABIDES, it marks positions at the fundamental rather than the last trade. Simulators that carry wealth and prices across periods, such as the Santa Fe artificial stock market (Arthur et al. 1997; LeBaron 2002), study long-run price dynamics rather than trading within a day. A held-out family in which the fundamental and positions carry over between days would test this limitation. Its days would not be independent, so intervals would resample whole multi-day runs, which leaves fewer samples.
- **The engine is a white box.** Agents can read the engine's source and parameters. This is a design choice, but it limits how far conclusions generalize.
- **Agent budgets are small.** 30 model calls per round and 30 s per command limit how much local experimentation an agent can do.
- **Time limits are wall-clock.** CPU load affects results; time is not yet charged as CPU time.

# 7. Next Steps

1. **Larger samples.** Add frontier models and more model families, and more repeats per market. New pairings are registered before they run.
2. **More mechanisms in held-out families.** Map "transfer against distance" systematically, with more than two families at different distances from training. A cross-engine check with ABIDES is RQ3.
3. **Interventions:**
   - hide the engine's source;
   - train on several markets;
   - show agents their score in unseen markets each round.
4. **Panel scores in H_v1,** so that the model comparison uses the same measure in both families.
5. **Infrastructure:**
   - `--network none` for the game container;
   - charge CPU time instead of wall-clock time;
   - a process limit;
   - update stale statements in the README.
6. **CodeClash:**
   - offer the two generic fixes as pull requests;
   - ask John for CodeClash's raw tournament logs, to rescore other arenas the same way.

# 8. Timeline

| Date | DEVLOG | Event |
|---|---|---|
| 10-26 | 001 | Setup: cloned CodeClash `f0694c6`; colima with 4 CPUs / 8 GB |
| 10-27 | 002–007 | Arena skeleton, engine, reference bots, three engine fixes; v1 checkpoint passes; 50 days per round |
| 10-27 | 008–009 | C6 completes after four aborted attempts (3 h 47 min, $0.885) |
| 10-27 | 010–012 | C6 progress evaluation; calibration attempt not adopted; v1 release |
| 10-27 | 013–017 | Other simulators reviewed; extended market facts; validation protocol 1.0; v1 scorecard (fails A1, A2) |
| 10-27 | 018–023 | P1 adopted; P2, P3, P4 rejected |
| 10-28 | 024–032 | ABIDES reference; P5 adopted; P4 re-test rejected; v2 frozen and scored (fails A1, A5) |
| 10-28 | 033–039 | v2 becomes the default; H generated (13 configurations); benchmark protocol 1.0 and panel |
| 10-28 | 040–043 | C6 protocol dry run; C7's first launch aborted; C7 played |
| 10-29 | 044–047 | C7 scored; workspace market file fixed; repeats planned; C8's first launch crashes, context-overflow fix |
| 10-30 | 048–050 | C8–C11 played and scored |
| 10-30 – 10-31 | 051–053 | H_v1 designed, generated and scored |
| 10-31 | 054 | This report; pipeline scripts committed |

The project ran from 2026-10-26 23:50 to 2026-10-31. Up to `2169034`, the fork has 65 commits on top of upstream `f0694c6`.

# 9. Incidents and Fixes

| DEVLOG | Problem | Found by | Fix |
|---|---|---|---|
| 002 | CodeClash runs `git fetch origin` at start, and the workspace had no origin | the first Docker run failed | a local bare repository as origin in the image |
| 006 | a quote 300 ticks away moved the market and earned $27.59 in a day | probe bot | the reference price ignores spreads over 30 ticks; background market orders capped at the reference ± 20 ticks |
| 006 | timeouts always fell on the bot started last | 5 parallel runs | a seeded per-day shuffle of the start order |
| 006 | one ordering stream for everyone: adding a bot changed others' PnL | a checkpoint side check | one ordering stream per participant |
| 008 | agent internet not cut off on macOS | "FAILED to disable internet" in CodeClash's log | `f6309d5`: iptables through `colima ssh -- sudo -n` |
| 008 | a VM stall over 10 s cost a valid bot a whole day | the new log checker | import time limit raised to 60 s |
| 008 | an agent inferred the seed rule `10000·r + d` and tuned on round 2's days | reading the agent's trajectory | hashed round seeds; seed file and logs root-only during play |
| 008 | both bots ran as `nobody` and could read or kill each other | review | one user ID and a mode-700 directory per bot |
| 010 | `git apply` silently did nothing inside the parent repository, so every "version" was the starter | cross-checking `trader.py` | `GIT_CEILING_DIRECTORIES` |
| 016 | A5 could not resolve 4–8 shares | smoke tests | revised before any validation run: only 16 shares and up must be significant |
| 019 | P1's fixed-point iteration diverged | the fit | Amendment 1: bisection |
| 024–025 | ABIDES descriptions taken from an online summary were wrong | running RMSC04 locally | corrected, checked against the pinned source |
| 036 | the dealer fit's bracket fails at κ = 0 | 6 failed candidate fits | a doubling scan from candidate 12 on (Amendment 1) |
| 037 | in v2 tournaments, agents' local simulator ran v1's defaults | reading C6 bots' docstrings | the workspace ships `market_params.json`; the arena always passes `--market-params` |
| 042 | endpoint rate limits (429) and laptop hibernation | manual inspection | a probe script and `caffeinate`, on power |
| 043 | forfeited rounds broke the checker and the scoring tools | C7 | the tools handle forfeits |
| 045 | a v1 tournament's workspace would simulate v2 | planning the repeats | a "Tournament market" commit before the first turn |
| 047 | one command's 4.35-million-character output overflowed the context; 90 retries, then the tournament crashed | C8 crashed | `9c137e4`: a context overflow ends the turn |
| 054 | the game container is not cut off from the network | code review for this report | not fixed yet; a scan finds no network calls in agent code |
| 054 | `repeats.md` swapped C8's and C9's per-call costs | cross-check for this report | corrected |

# Appendix A: Glossary

| Term | Meaning |
|---|---|
| tick | the smallest price step, $0.01 |
| limit / market / IOC order | an order with a price / without a price / fill what you can and cancel the rest at once |
| order book | all resting limit orders, by price |
| bid / ask / mid / spread | best buy price / best sell price / their mean / their difference |
| maker / taker | an order that rests in the book / an order that trades on arrival |
| market maker | a trader who quotes both sides to earn the spread |
| fundamental (F) | the stock's "true value", hidden from bots |
| PnL | cash + position × closing fundamental, in dollars |
| background traders | the 21 rule-based participants of the market |
| starter | the bot both players use in round 0 |
| version | one distinct code of one player, by fingerprint |
| final version | a player's last version |
| v1 / v2 | the two training markets: engine defaults / with P1 and P5 |
| H / H_v1 | the two held-out families: v2's mechanisms, 13 configurations / v1's mechanisms, 26 configurations |
| the 13 matched | H_v1's configurations that share every parameter with H's |
| static score | a version trading alone with the background for 100 evaluation days |
| panel score | a version trading with each of 7 frozen opponents, averaged |
| Δ_train / Δ_held | final version minus starter, in training / in the held-out family |
| G | transfer gap, Δ_train − Δ_held |
| τ | Kendall's correlation between training and held-out rankings |
| P_train / P_held | panel scores in training / in the held-out family |
| spread / value / holding | the three parts of attribution (Section 3.10) |
| Tier A / B / C | the validation checks: must pass / reported / reported only |
| oracle | a reference strategy that sees the fundamental, showing that skill pays |
| P1–P5 | the five mechanism proposals from v1 to v2 |
| evaluation days | days with seeds from 1,000,000, disjoint from tournament days |
| significant / n.s. | the 95% interval excludes / includes zero |

# Appendix B: Codebase Architecture

```
CodeClash/                               a fork of upstream CodeClash (from f0694c6)
├── codeclash/
│   ├── agents/minisweagent.py           [changed] a context overflow ends the turn (9c137e4)
│   ├── utils/internet_control.py        [changed] agent internet cut-off on macOS + colima (f6309d5)
│   ├── arenas/__init__.py               [changed] registers MarketClashArena
│   └── arenas/marketclash/              [new] the arena
│       ├── marketclash.py (271)         arena class: defaults, market parameters, seeds, validation, round, results
│       ├── MarketClash.Dockerfile       python:3.11-slim + numpy 2.1.3; runtime/ → /workspace
│       ├── runtime/                     copied into the image; every agent's workspace
│       │   ├── run_market.py (239)      the trusted command-line runner
│       │   ├── trader.py (27)           the starter
│       │   ├── README.md                rules for the agents
│       │   ├── market_params.json       v2's parameters, for local simulation
│       │   └── market/
│       │       ├── orderbook.py (149)   order book: price-time priority, IOC, self-trade prevention
│       │       ├── fundamental.py (64)  fundamental: OU plus jumps
│       │       ├── background.py (386)  background traders, with the optional P1–P4 mechanisms
│       │       ├── sandbox.py (256)     bot processes, per-bot users, timeouts and errors
│       │       └── simulation.py (353)  a trading day: snapshot, execution, limits, settlement, logs
│       ├── markets/                     v2.json; heldout/ (H, 13); heldout-v1/ (H_v1, 26)
│       ├── baselines/                   reference and probe bots
│       ├── panel/                       the frozen panel (panel.json with SHA-256 hashes)
│       └── tools/                       validation, scoring and analysis tools (below)
├── configs/
│   ├── pvp/MarketClash__…__s50.yaml     v1 tournament config
│   ├── pvp/MarketClash__…__s50__v2.yaml v2 tournament config
│   └── test/marketclash.yaml            smoke-test config
├── marketclash/
│   ├── DEVLOG.md                        development log, one entry per update
│   ├── doc/                             proposals, validation protocol, benchmark protocol, this report
│   ├── results/                         reports (.md) and raw data (.json) per study
│   └── scripts/                         the queue and scoring scripts that ran
├── tests/arenas/test_marketclash*.py    MarketClash tests
└── logs/                                (not in git) tournament logs and scoring outputs
```

**Tools in `MC/tools/`:**

| Tool | Role |
|---|---|
| `evaluate.py` | paired multi-day runs, evaluation seeds, bootstrap intervals |
| `inspect_tournament.py` | tournament log checks and per-round summary |
| `progress.py` | version rebuild and progress evaluation; `run_in_docker` runs every bot with `--network none` |
| `rankings.py` | static scores of every version in each market, τ, the reproduction check |
| `panel.py` | panel scores |
| `attribution.py`, `attribute_versions.py` | PnL attribution |
| `outcomes.py` | the protocol's outcomes |
| `compare_heldout.py` | H against H_v1 |
| `heldout_markets.py` | held-out generator (`--family v2`/`v1`) |
| `fit_flow_learning.py` | the fit of P1's θ and ρ |
| `validate_market.py` | validation protocol 1.0 scorecards |
| `diagnose_market.py`, `market_facts.py`, `stylized_facts.py`, `calibrate_market.py` | market diagnostics and facts |
| `matchup.py` | explains a two-bot result |
| `zoo.py` | reference strategies for A2 and A3 |
| `checkpoint.py` | v1 checkpoint experiments |
| `abides_reference/` | the ABIDES RMSC04 reference |

**How the parts connect:**

1. **Start.** `codeclash run` reads the config and creates a `PvpTournament`.
2. **Containers.** The arena builds the image `codeclash/marketclash`, with one container per player whose workspace is a copy of `runtime/`. If needed, it commits the tournament's `market_params.json`.
3. **Each round.** The agent edits `trader.py` in its offline container; the code is validated; the game container runs `run_market.py` for 50 days; the mean daily PnLs are read.
4. **Scoring.** After the tournament, the tools read the logs on the host and rerun every version on evaluation days in `docker run --network none`. `outcomes.py` and `compare_heldout.py` only aggregate, without simulating.

# Appendix C: Reproduction from Scratch

**1. Environment (macOS):**

```bash
brew install colima docker uv pandoc
colima start --cpu 4 --memory 8
git clone git@github.com:XinyuGuan/MarketClash.git CodeClash && cd CodeClash
uv sync --extra dev
export OPENROUTER_API_KEY=...       # only needed to play tournaments
```

**2. Tests and a smoke run:**

```bash
uv run pytest tests/arenas/test_marketclash*.py tests/test_context_overflow.py tests/test_internet_control.py
#  expected: 78 passed
uv run codeclash run configs/test/marketclash.yaml
#  expected: logs/<user>/PvpTournament.MarketClash.r2.s3.p3.…, about 2 min
```

**3. Reproduce the scoring only (no model cost).** This needs the tournament logs `logs/cN/`, which are not in git:

```bash
T=codeclash/arenas/marketclash/tools
uv run python $T/progress.py logs/c11/PvpTournament.* --out logs/c11/progress
uv run python $T/rankings.py logs/c11/progress --out logs/c11/rankings
#  expected: "v2_reproduces_progress_evaluation" is 13/13 in rankings.json
#  then the commands of Section 4.5; the results should equal marketclash/results/c11/
uv run python $T/retest.py logs/c6 logs/c7 logs/c8 logs/c9 logs/c10 logs/c11 --out logs/retest   # about 15 min
uv run python $T/cross_setting.py logs/c6 logs/c7 logs/c8 logs/c9 logs/c10 logs/c11 \
    --retest logs/retest/retest.json --out marketclash/results/cross-setting
#  expected: marketclash/results/retest.md and cross-setting.md (Section 5.8)
```

**4. Reproduce the figures only (no logs needed, seconds):**

```bash
uv run python marketclash/doc/report/make_figures.py
uv run python marketclash/doc/report/make_cartoon.py
```

`compare_heldout.py` needs `logs/cN/rankings*/results.json`. Without the logs, `marketclash/results/heldout-v1/compare.json` is its output.

**5. Reproduce the market validation (no model cost):**

```bash
uv run python $T/validate_market.py --help                           # scorecards
uv run python $T/heldout_markets.py --family v1 --candidates 36 --out logs/heldout-v1
#  expected: the same 26 accepted candidates as codeclash/arenas/marketclash/markets/heldout-v1/
```

**6. Play tournaments again (model cost; results will differ):**

```bash
caffeinate -is marketclash/scripts/run_queue.sh c12:v2 >> logs/queue.log 2>&1
```

- **What a rerun is.** The tournament seed is random and model outputs are not reproducible, so a rerun is another repeat of the experiment, not a replay.
- **Expected cost.** 2.5–4 hours and $0.7–1.5 per tournament, plus 3.5–5.3 hours of scoring.

# Appendix D: Changes to CodeClash Core

The fork makes two functional changes to CodeClash core. Both are generic and could go upstream. The other changes register the arena and add documentation, configs and tests.

- **`f6309d5`: agent internet cut-off on macOS with colima.**
  - **The problem.** CodeClash cuts a container's internet with `sudo -n nsenter -t <pid> -n iptables` on the host. On macOS the Docker daemon and the container's process live in the colima VM, and the Mac has no passwordless sudo, so the agents in C6's first attempt had internet.
  - **The fix.** On macOS with colima, the same rules run through `colima ssh -- sudo -n`; the rules themselves are unchanged.
  - **Verified.** A container reaches pypi.org before, gets `URLError` while cut off (loopback still works), and reaches it again after.
- **`9c137e4`: a prompt that outgrows the context window ends the turn.**
  - **The problem.**
    - In C8's round 12, V4 Flash ran `cat /logs/edits/*`, which put 4.35 million characters, about 1.1 million tokens, into its prompt, over the limit of 1,048,576.
    - CodeClash retried each failing call 90 times, about 85 minutes, and then the tournament crashed.
  - **The fix.**
    - "maximum context length" or litellm's `ContextWindowExceededError` raises a new `ContextWindowExceeded`, handled like a step limit.
    - The round is then played with the code as the agent left it.
    - Outputs are deliberately not truncated, to keep the scaffold identical to C6 and C7.
  - **Verified live.** It fired in C11's round 14, where it ended only that turn, and the tournament went on.

The full diffs of the two commits on core files. `build_report.py` fills them in from git; they appear in `report.docx`.

<!-- CORE-DIFFS -->

# Appendix E: Main Source Code

The full source of the arena, the engine, the evaluation protocol, and market generation and validation, at the report's code version. `build_report.py` fills it in from the repository; it appears in `report.docx`. The other files are listed in Appendix B.

<!-- SOURCE-LISTINGS -->

# Appendix F: Pre-Registrations and Amendments

| What | Fixed | Before | Later amendments |
|---|---|---|---|
| Validation protocol 1.0 | 10-27 (`472ed26`) | the first scorecard | A5 relaxed to "16 shares and up" after smoke tests, before any validation run |
| P1 | proposal, DEVLOG 018 | implementation and tests | Amendment 1: bisection for the fixed point, before any check was measured |
| P2, P3 | adoption rules in their proposals | tests | none |
| P4 | proposal, DEVLOG 022 | tests | Addendum 1: re-test on v1 + P1 + P5, before measuring |
| P5 | proposal, DEVLOG 027 | tests | none |
| v2's scorecard | scored once on block 1 after freezing | — | A5 failed, reported, v2 not changed |
| H's generator | ranges, rule and seed (`838d41e`) | its first run | Amendment 1: doubling scan from candidate 12, before it was drawn; no acceptance changed |
| Benchmark protocol 1.0 | 10-28 10:32 (`ff2c0a1`) | C6's dry run and C7 | none |
| Repeats C8–C11 | DEVLOG 046 (`f8d1b09`, 10-29 04:02) | C8's start (04:03) | none |
| H_v1 | DEVLOG 051 (`0e0ab5a`, 10-30 14:48:31) | generation (14:48:59) | none |

**Tool changes after the protocol, none of which changes an outcome's definition:**

- `progress.py` scores a tournament in its own market (DEVLOG 040);
- `outcomes.py` added, reproducing the earlier hand computation exactly (041);
- forfeited rounds handled (043);
- the version rebuild writes the tournament's market file (045);
- `rankings.py --markets` and `outcomes.py --held-out` (051).

**Small gaps between the protocol's text and the code:**

- τ's 5-version minimum is in the code, not in the text.
- The text says "the version in the last round", the code takes "the last distinct version". The two agree in all six tournaments.
- The 0.5 s evaluation time limit is not in the text.
- Secondary outcome 5 (tournament score against static score) uses the progress evaluation's 200-day static runs, not rankings' 100 days.

# Appendix G: Why A5 Could Not Be Measured in ABIDES

MarketClash's engine is our own (`MC/runtime/`, about 1,200 lines); it is not built on ABIDES. ABIDES is a separate simulator that we ran as a reference: its standard RMSC04 configuration went through the same checks A1–A7 (Section 3.6). The two have similar parts, an order book, background traders and a fundamental value, but they advance time differently, and that decides whether A5 can be measured.

## G.1 How A5 is measured

A5 runs the same seed twice, once with a metaorder (a large order executed in pieces over a period) and once without. The difference between the two mid-price paths is the metaorder's impact (`impact_day` in `MC/tools/diagnose_market.py`). This requires the two runs to be identical apart from the metaorder.

## G.2 MarketClash: synchronous steps

- At each step every participant decides on the same snapshot, and the actions are then applied in a random order (`MC/runtime/market/simulation.py:249-301`).
- Each participant has its own random stream, and the order of execution comes from a priority each participant draws for itself. Adding or removing a participant does not reorder the others or change their random numbers (lines 106–108 of the same file: common random numbers).
- The runs with and without the metaorder therefore see the same random draws for everyone else; the only difference is the metaorder.

## G.3 ABIDES: a simulated clock with message delays

- ABIDES is a discrete-event simulator with nanosecond time. Each agent wakes at random times and sends messages to the exchange; a message arrives after a delay, and the order that arrives first trades first.
- The **latency model** sets the delay between every pair of agents. RMSC04 places each agent at a random point on a line from Seattle to New York, and the delay is the distance divided by the speed of light (`generate_latency_model` in `abides_markets/utils/__init__.py`).
- The latency model is generated once for the whole set of agents, from a seed drawn from the global random state. Adding an agent means generating it again, which redraws every agent's position:
  - ABIDES's own `config_add_agents` does this, with the comment "adding an agent to the config implies modifying the latency model";
  - our reference script does the same (`MC/tools/abides_reference/run_rmsc04_strategies.py`, line 155), and its header states that its sessions are not paired.
- With every delay changed, orders reach the exchange in a different sequence and the whole day's trading changes. The difference between the two runs then mostly reflects a different day, not the metaorder.

## G.4 Why A2 can be measured but A5 cannot

- A2 asks only whether a strategy earns on its own, from its daily PnL, so it needs no pairing. A4 was also run unpaired in ABIDES (`marketclash/results/abides-rmsc04.md`).
- A5's effect is small. In v2, even with pairing, 16 shares over 100 steps move the mid by 1.72 ticks, while v2's fundamental has a standard deviation of 2 ticks per step, about 20 ticks over 100 steps. Without pairing, the effect is lost in that noise.

## G.5 Could it be measured?

In principle, yes: keep every original agent's position, add one only for the new agent, and then check that the two runs really pair. That needs a change to ABIDES's configuration, which we have not made, so ABIDES's A5 is reported as not measured.

# References

- Arthur, W. B., Holland, J. H., LeBaron, B., Palmer, R., & Tayler, P. (1997). Asset pricing under endogenous expectations in an artificial stock market. In *The Economy as an Evolving Complex System II*.
- Bailey, D. H., Borwein, J., López de Prado, M., & Zhu, Q. J. (2014). Pseudo-mathematics and financial charlatanism: The effects of backtest overfitting on out-of-sample performance. *Notices of the AMS*.
- Byrd, D., Hybinette, M., & Balch, T. H. (2020). ABIDES: Towards high-fidelity multi-agent market simulation. *ACM SIGSIM PADS*.
- Cont, R. (2001). Empirical properties of asset returns: stylized facts and statistical issues. *Quantitative Finance*.
- Glosten, L. R., & Milgrom, P. R. (1985). Bid, ask and transaction prices in a specialist market with heterogeneously informed traders. *Journal of Financial Economics*.
- Kyle, A. S. (1985). Continuous auctions and insider trading. *Econometrica*.
- Lanctot, M., et al. (2017). A unified game-theoretic approach to multiagent reinforcement learning. *NeurIPS*.
- LeBaron, B. (2002). Building the Santa Fe artificial stock market. Working paper, Brandeis University.
- Lillo, F., & Farmer, J. D. (2004). The long memory of the efficient market. *Studies in Nonlinear Dynamics & Econometrics*.
- Madhavan, A., Richardson, M., & Roomans, M. (1997). Why do security prices change? A transaction-level analysis of NYSE stocks. *Review of Financial Studies*.
- Mascioli, C., Gu, A., Wang, Y., Chakraborty, M., & Wellman, M. P. (2024). A financial market simulation environment for trading agents using deep reinforcement learning. *ACM ICAIF*.
- Samuelson, P. A. (1965). Proof that properly anticipated prices fluctuate randomly. *Industrial Management Review*.
- Tóth, B., et al. (2011). Anomalous price impact and the critical nature of liquidity in financial markets. *Physical Review X*.
- Tóth, B., Palit, I., Lillo, F., & Farmer, J. D. (2015). Why is equity order flow so persistent? *Journal of Economic Dynamics and Control*.
- Wah, E., & Wellman, M. P. (2013). Latency arbitrage, market fragmentation, and efficiency: A two-market model. *ACM EC*.
- Yang, J., et al. CodeClash (the CodeClash project).
