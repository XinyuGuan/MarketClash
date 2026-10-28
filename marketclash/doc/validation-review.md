# Validation Review Summary · 2026-10-27

After the v1 market passed 6 of 15 regularities of real markets ([`results/calibration.md`](../results/calibration.md),
[`results/market-facts-v1.md`](../results/market-facts-v1.md)), we asked deep-research tools how to
design and validate the market, which other metrics exist, and whether to add more stocks. The open
prompt gave our method, the 15 results and our diagnosis (background liquidity anchored on the mid
rather than on value), plus two clarifications: the sampling of the returns, and that "better" means
higher risk-adjusted profit across unfamiliar markets and opponents.

There were four responses:
- two from one tool: an early version, and a revision that adds evidence on mechanisms and an
  experiment plan;
- two from another tool: an English version, and a revised version with a metric catalog and a
  repair plan for each failure.

The reports are generated research material and are not included; this page records what we took
from them. Numbers they marked as unverified are not repeated here.

## Points of agreement

- **Stop counting passes.** "6 of 15" mixes implementation correctness, resemblance to a real market
  and fitness for evaluating trading programs. A future 15 of 15 would not settle realism either.
- **Return predictability is the one failure that must be fixed.** It is a free lunch that confounds
  "the bot got better". Whether it is exploitable after costs has to be measured with simple
  strategies.
- **The most informative result is the combination: order signs have memory, yet prices are
  predictable.** Real markets show persistent order flow with nearly unpredictable prices, because
  liquidity compensates for the predictable part of the flow:
  - Lillo & Farmer, 2004;
  - Bouchaud, Gefen, Potters & Wyart, 2004 (an impact kernel that decays over time).

  v1 lacks that compensation.
- **The square-root law concerns metaorders.** It describes one trading decision executed over many
  child orders (Tóth et al. 2011). Impact is concave only when the execution is shorter than the
  book's memory (Bucci et al. 2019).
- **Several facts are not expected of a single synthetic stock within a day:**
  - gain/loss asymmetry and the leverage effect are documented mainly in daily index data. A
    re-examination of Cont's facts on intraday individual-stock returns did not consistently find
    them (Ratliff-Crain et al. 2025).
  - the intraday U-shape needs an opening and a close, which the market does not model.
  - real cancellation ratios reflect fragmentation and high-frequency quoting. The relevant property
    is whether stale quotes can be picked off.
  - volatility memory cannot be measured with independent 1,000-step days. Longer runs are needed, or
    an information-arrival process introduced as a declared assumption.
- **Validate for the purpose.** That means:
  - an exploitability zoo of simple strategies, run with realistic costs;
  - an oracle that knows the fundamental, to measure how much room there is for skill;
  - profit attribution against the known fundamental;
  - paired seeds and a frozen panel of reference opponents;
  - checking that bot rankings survive other background configurations;
  - welfare and price-efficiency metrics (price–fundamental error, surplus) as a secondary result.
- **Stay single-asset for now.** Multiple stocks would copy the predictability rather than fix it.
  A later 2–3 asset extension needs a common factor and cross-asset traders.

## A correction to our diagnosis

Our summary that the established simulators "anchor background liquidity on the fundamental"
([`background-models.md`](background-models.md)) was too strong:
- ABIDES's value agents use their estimate only to choose buy or sell, and price relative to the
  opposite best;
- ABIDES's market makers quote around the mid, as v1's do.

Moreover, ABIDES's own validation also failed absence of autocorrelation. Anchoring on value is
therefore not a sufficient explanation, and the reports propose that liquidity must also respond to
the information in order flow. The step-0 diagnostics ([`results/diagnostics-v1.md`](../results/diagnostics-v1.md))
test this.

## Where the reports misread MarketClash

- **"The square-root test measures single trades."** It already injects metaorders against the same
  day without them. The fair criticisms are that it covered only one duration, sizes from 2 to 40
  shares, and no measurement after completion. Step 0 extends all three.
- **"MarketClash builds on PyMarketSim."** It uses its own engine; see [`engine-survey.md`](engine-survey.md).

## Disagreements

- **What to change first.**
  - One tool proposes two changes at once: liquidity placed around noisy value estimates and
    re-priced when the estimate changes, and market makers that update only on unexpected order flow
    (Madhavan, Richardson & Roomans 1997; Glosten & Milgrom 1985).
  - The other proposes three separate mechanism experiments:
    - liquidity that replenishes on the side opposite recent trades (Mastromatteo, Tóth & Bouchaud
      2014);
    - persistent order aggressiveness (Gu & Zhou 2009);
    - state-dependent cancellation (Mike & Farmer 2008).

    It keeps value anchoring and asynchronous timing as controls.
- **Cancellations.** The verdicts range from "fix the order of magnitude" through "harmonize the
  counting first" to "cosmetic". We will measure order lifecycles and stale-quote profits rather than
  target a ratio.

## Adopted

1. **Step 0: measure before changing the model.** Done in [`results/diagnostics-v1.md`](../results/diagnostics-v1.md).
2. **A tiered protocol, fixed before the next model change:**
   - must pass: no free lunch at stated horizons, impact that is concave and partly decays, and
     sensible responses to shocks;
   - report with confidence intervals: spread, depth, volatility clustering, order-sign memory,
     quote staleness;
   - report only: hump-shaped depth, U-shape, gain/loss asymmetry, leverage.
3. **A criterion for principled mechanisms.** A mechanism counts as principled only if all three
   hold:
   - its behaviour has independent empirical or theoretical support;
   - its parameters come from micro-level evidence, not from the facts used for validation;
   - its expected effect on every metric is written down before it is added.

   Each mechanism is then tested on its own with an ablation.
4. **Four seed classes:** calibration, development (ablations), frozen validation (used once per
   model version), and final evaluation.
5. **Background code visibility is a threat to validity.** Agents read the background traders' source
   in most C6 rounds:
   - V4.1 Flash read `market/background.py` in 15 of 15 rounds;
   - V4 Flash read it in 8 of 15.

   Final evaluations should use background configurations the agents have not seen.

## Pointers worth following

- **LOB-Bench** (Nagy et al., ICML 2025) compares simulated and real order books on conditional and
  unconditional statistics, with discriminator scores. It is a precedent for realism evaluation at
  ICML, and a possible common yardstick for v1, ABIDES and PAMS.
- **Order-splitting traders** with heavy-tailed parent-order sizes as the source of order-sign memory
  (Tóth et al. 2015).
- **Calibration with uncertainty:** the method of simulated moments, or Bayesian estimation (Platt
  2020). Calibrate on micro data and keep macro facts for validation.
- **Empirical game-theoretic analysis** of the background population (Wellman et al.). If the
  background is far from equilibrium, part of any bot's improvement is exploiting its mistakes.
