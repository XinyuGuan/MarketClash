# Engine Survey Summary · 2026-10-27

Before investing further in our own market engine, two deep-research reports surveyed open-source
limit-order-book simulators that could replace it or contribute components:

- **Report A** followed a constrained prompt: OSI license, offline operation, Python API, extensibility,
  fixed-seed determinism, an external-agent interface, a broad background-trader zoo, and published
  stylized-fact evidence. It compared 8 candidates from repository metadata, license texts and source
  reading, and ran no code.
- **Report B** had an open prompt with the proposal and John's feedback as context. It screened 25
  projects, pinned commits, ran 270 upstream tests on four engines plus small semantic probes, and also
  covered CodeClash integration, evaluation design and research directions.

The reports themselves are generated research material and are not included; this page records what
we took from them. Both were verified against GitHub on 2026-10-27, and their pinned commits agree.

## Decision

**Keep the v0 engine.** No candidate meets the requirements out of the box, and the engines that come
closest would still need the parts we have already built: self-trade prevention, trusted accounts and
limits, a sandboxed bot protocol and a seeded step scheduler. Report B's lightweight route ("Bourse
order book plus our own scheduler, accounts and background traders") describes the v0 architecture.
ABIDES's main advantage, a network-latency model, does not apply: MarketClash deliberately uses
discrete steps with a seeded random execution order so that computation speed gives no advantage.
Adopting ABIDES-JPMC would also mean maintaining a repository archived in June 2025 with outdated
dependencies.

Instead we borrow background traders and calibration references (below), and turn mechanism
differences between engines into experiment switches.

## Candidates

| Project | License | Default-branch HEAD | Strength | Verdict for MarketClash |
|---|---|---|---|---|
| [PAMS](https://github.com/masanorihirano/pams) | EPL-1.0 | 2026-10-01 | Clean Python platform, FCN traders, multi-market | Uniform execution price (see probes); reference only |
| [ABIDES-JPMC](https://github.com/jpmorganchase/abides-jpmc-public) | BSD-3-Clause | 2023-12-13, archived | Latency-aware kernel, RMSC population configs, mean-reverting oracle | Calibration reference |
| [ABIDES (original)](https://github.com/abides-sim/abides) | BSD-3-Clause | 2020-11-19 | Broadest trader zoo (ZI, HBL, order-book imbalance, market makers) | Trader donor |
| [Bourse](https://github.com/zombie-einstein/bourse) | MIT | 2024-04-16 | Rust order book with Python API, seeded step environment | Engine-only; consider if profiling ever demands a compiled core |
| [PyMarketSim](https://github.com/umichsrg/pymarketsim) | MIT | 2025-03-26 | ZI, informed ZI, HBL, spoofer; private-value markets | Trader donor (spoofer for RQ2) |
| [BSE](https://github.com/davecliff/BristolStockExchange) | MIT | 2025-04-13 | ZIC, ZIP, PRZI family | Trader donor |
| [PyMicrostructure](https://github.com/BBieganowski/pymicrostructure) | MIT | 2024-08-24 | Composable market-maker and informed strategies | Ideas only |
| [MicroSim](https://github.com/cpu23/MicroSim) | MIT | 2026-08-13 | Integer prices, logical time, separate agent RNG streams | Ideas only (no fundamental process) |
| [MAXE](https://github.com/maxe-team/maxe) | MIT | 2020-08-17 | C++ engine with pro-rata matching | Not pursued |
| [TBSE](https://github.com/MichaelRol/Threaded-Bristol-Stock-Exchange) | MIT | 2021-10-05 | Threaded BSE | Not reproducible: thread scheduling affects order arrival |

Excluded: JAX-LOB/AlphaTrade (no license grant found), JaxMARL-HFT (Apache-2.0, but built on historical
LOBSTER data and JAX, which cannot run arbitrary generated Python), BSE2 (the public repository
contains only a README), Wellman's Java MarketSim (no verified public repository), and
backtesting or RL frameworks without an endogenous multi-agent market (hftbacktest, NautilusTrader,
Backtrader, LEAN, FinRL, TensorTrade). QuantReplay and exchange-core are realistic exchange cores but
heavy, with no background-trader population.

## Verified mechanism differences

| Probe | PAMS | ABIDES-JPMC | Bourse | MarketClash v0 |
|---|---|---|---|---|
| Market buy of 2 against asks 100×1 and 101×1 | fills 101, 101 | 100, 101 | 100, 101 | 100, 101 |
| One account crosses its own resting order | trades | trades | trades | blocked (self-trade prevention) |

- **PAMS executes all volume matched by one incoming order at a single price.** This is by design: the
  `_execution` docstring (commit `6cd5381`) states that "all the matched volumes are executed at a
  single price, which is determined by the last matched pair including a limit order." It is not the
  per-level execution of a continuous double auction. Report A described PAMS's priority rules but did
  not notice the pricing rule, and recommended PAMS as the default engine; Report B's probe found it,
  and we confirmed it in the source.
- **No probed engine has self-trade prevention**, so it has to be enforced in the trusted matching path.
- **PyMarketSim's event queue takes a seed but shuffles with the global `random` module**, so a fixed
  queue seed does not fix the event order (found by both reports; probed in Report B).
- The PAMS, ABIDES-JPMC and Bourse probe results come from Report B's evidence package; the v0 results
  come from the same probes run against our order book.

## Components worth borrowing

| Component | Source | License | Use |
|---|---|---|---|
| Heuristic belief learning (HBL), ZI-C, order-book imbalance traders | ABIDES (original) | BSD-3-Clause | Richer, adaptive background population |
| ZIP, PRZI / PRSH | BSE | MIT | Adaptive opponents with a long research record |
| Spoofer, informed ZI | PyMarketSim | MIT | Planted positives for the manipulation detector (RQ2) |
| RMSC04 population mix, sparse mean-reverting oracle parameters | ABIDES-JPMC | BSD-3-Clause | Reference points for calibrating our background and fundamental |

MarketClash is MIT-licensed; code ported from BSD or MIT projects keeps its copyright notice. PAMS is
EPL-1.0, so we use it as a reference only and do not copy its code.

## Mechanism switches instead of a second engine

Engines disagree on mechanism details, and that disagreement is itself useful: a central research
question is whether an agent's improvements reflect trading skill or exploit assumptions of the
simulator. Rather than adopting a second engine, MarketClash can expose such choices as switches and
change one at a time:

- closing mark: fundamental, last trade or mid (already implemented, `mark`);
- execution price: per-level (current) or uniform, as in PAMS;
- self-trade prevention policy: cancel newest (current), cancel oldest, or off;
- information: whether the fundamental path is revealed in logs (already implemented).

A second engine (an ABIDES or Bourse adapter) remains an option for cross-environment checks later.

## Evaluation points adopted

From Report B, checked against the v0 code:

1. Turn "agents compete in a meaningful manner" into testable criteria: see
   [`v1-checkpoint.md`](v1-checkpoint.md).
2. Final static and progress evaluations use seeds and scenarios that agents never see; tournament logs
   are visible to every agent.
3. Sharpe ratios over a few days are noise. Report scores with confidence intervals over many days, and
   use paired comparisons on common days.
4. The starter bot has three parameters, so the task risks becoming parameter tuning. Add a control
   condition: parameter search on the starter bot versus full code editing, with the same budget.
5. CodeClash already has an economic arena (SCML), so novelty rests on market microstructure and code
   evolution, not on being the first economic arena.
6. "An inventory-aware market maker beats a naive one" is a conditional diagnostic (it should hold where
   inventory risk and adverse selection are material), not an unconditional validation gate.
7. Every profit has a counterparty. The day logs already report background PnL by trader type; the
   analysis should say who funds the winners (currently mostly noise traders).
8. Related work to cite for collusion: [Strategic Collusion of LLM Agents](https://arxiv.org/abs/2410.00031).

Report B suggests two main research questions for a first paper: whether competitive progress
generalizes to fixed opponents and unseen scenarios, and whether agents exploit simulator assumptions.
