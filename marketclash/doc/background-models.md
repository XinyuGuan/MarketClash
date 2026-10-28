# Background Trader Models in Open-Source Simulators

How three open-source simulators from the [engine survey](engine-survey.md) build their background
markets, read from their source at the pinned commits, and what that means for MarketClash. Written
after the first calibration attempt ([`results/calibration.md`](../results/calibration.md)): rather
than adding mechanisms until the stylized-fact checks pass, follow designs that are established in
the literature, and report what they reproduce.

## ABIDES-JPMC (`f9cbe51`, BSD-3-Clause)

`abides-markets/abides_markets/configs/rmsc04.py`, the standard background configuration:

| Agents | Count | Behaviour (source) |
|---|---|---|
| Noise | 1,000 | Wake once, at a time drawn from a U-quadratic distribution between 09:00 and 16:00, and send one order at the opposite best price, i.e. a market order (`agents/noise_agent.py`). They take liquidity and never rest orders around the mid. Run locally, about 45–58 of them trade in the default 30-minute session. |
| Value | 102 | Poisson arrivals, about every 175 s. Each observes the fundamental with noise (variance `r_bar/100` = 1,000, a standard deviation of about 32 cents), updates a Kalman estimate under a mean-reverting prior, and predicts the closing value. RMSC04's `sigma_s = 0` is the oracle's parameter. The agents keep their class default of 100,000 per nanosecond, so after a typical wait their prior variance dwarfs the observation noise. **In effect the estimate is the latest noisy observation**, much like v1's memoryless fundamental traders. The projection to the close moves it by under 0.3% of the gap within a 30-minute session. If the valuation is above the mid they buy, otherwise they sell: 10% at the opposite best, otherwise a limit order up to twice the spread from the opposite best. They cancel their orders at each wake-up (`agents/value_agent.py`; `configs/rmsc04.py` lines 127 and 190–205). |
| Market makers | 2 | Adaptive percentage-of-volume makers, waking about every 60 s. They cancel all orders and place a ladder of 10 levels per side around the mid, shifted by order-flow imbalance (`price_skew` 4). The window is an EWMA of the observed spread (α 0.75, starting at 50 ticks), and the levels are spaced max(1, round(5 · window)). Each level holds 2.5% of the volume of the last 60 s, at least one share (`agents/market_makers/adaptive_market_maker_agent.py`). |
| Momentum | 12 | Poisson wake-ups about every 37 s. They compare 20- and 50-observation moving averages of the mid and send a marketable order in the trend's direction (`agents/examples/momentum_agent.py`). They need 51 observations first, about 31 minutes on average. Run locally, their first fill comes at step 864–888 of 1,000, so they trade only in the last minutes of the default 30-minute session. |

Order sizes of noise agents come from a mixture: 70% near 100 shares, 20% log-normal (median about
18), and the rest at 200–1,000 (`models/order_size_model.py`). Momentum agents trade 1–9 shares.

**The fundamental is a sparse mean-reverting oracle with rare "megashocks"**
(`oracles/sparse_mean_reverting_oracle.py`). Its reversion rate (1.67e-16 per nanosecond) gives a
half-life of about 48 days, and megashocks arrive about once in 11 years. Within a session it is
therefore effectively a random walk: the standard deviation over the default 30 minutes
(09:30–10:00) is about 67 cents on a value of $1,000.

**Correction (2026-10-28).** This page first called the oracle "close to the OU-plus-jumps process
MarketClash uses". That was wrong. MarketClash v1's fundamental reverts with a half-life of about 140
of the day's 1,000 steps, around a daily mean that the opening price reveals.

**Second correction (2026-10-28).** The first correction also said that RMSC04 switches off the value
agents' learning. That was wrong too: its `sigma_s = 0` is passed to the oracle, not to the agents.
This was found by running RMSC04 locally, where prices tracked the fundamental, and confirmed in the
local source.

Evidence: "Get Real" (Vyetrenko et al., 2019, arXiv:1912.04941) tested two ABIDES configurations, 100
ZI agents, and 50 ZI + 25 HBL + 24 momentum + 1 market maker. Heavy tails and aggregational
normality were reproduced, and volatility clustering qualitatively. **Absence of autocorrelation was
not reproduced by either configuration.** The volume–volatility correlation and the intraday U-shape
of volume were not reproduced either.

## PAMS (`6cd5381`, EPL-1.0; implement from the papers, do not copy code)

`pams/agents/fcn_agent.py`, the fundamental–chartist–noise model of Chiarella & Iori (2002), standard
in the artificial-market literature (Mizuta and co-authors). Each agent has its own random weights
w_F, w_C, w_N (exponential distributions), a horizon τ and a time window, and forms the expected log
return

    r̂ = [w_F · (1/τ) · log(F / P) + w_C · mean recent log return + w_N · ε] / (w_F + w_C + w_N)

It then places one limit order at its expected future price P · exp(r̂ · window), shaded by a random
margin and kept for the window length. Liquidity therefore sits around many heterogeneous expected
prices, partly anchored on value, not around the current mid.

`examples/fat_tail.ipynb` (a port of plhamJ's sample) uses 1,000 FCN agents with no chartists (w_C
mean 0; w_F and w_N mean 1) and windows of 100–500 steps over one long session. Its documented
results:
- returns that are fat-tailed;
- volatility clustering that lasts tens of lags, endogenous to the agents and the book, with no
  exogenous volatility process;
- returns uncorrelated beyond a few lags, with a negative lag-1 autocorrelation from bid-ask bounce
  of trade prices.

The notebook notes that much of the kurtosis comes from spikes when one side of the book empties.

## PyMarketSim (`336cfae`, MIT)

`marketsim/agent/zero_intelligence_agent.py`, the Wellman group's background model, used in the
spoofing study the proposal cites (Wang & Wellman, 2017). Each zero-intelligence agent:
- estimates the end-of-period fundamental, (1−ρ)·mean + ρ·current value, with ρ from the
  mean-reversion rate and the time left;
- picks a random side;
- places one unit at its estimate plus a private value, shaded by a random surplus;
- takes the best quote when it is already good enough.

The heuristic-belief-learning (HBL) agents in the same repository form beliefs from past order
outcomes.

## What the three have in common, and what MarketClash v1 does differently

In all three, **the value estimate drives the main background traders**, though not always their
prices:

| | Main traders | Side chosen by | Price set relative to |
|---|---|---|---|
| ABIDES RMSC04 | value agents (Bayesian estimate) | the estimate versus the mid | the opposite best quote |
| ABIDES RMSC04 | adaptive market makers | — | the mid |
| PAMS FCN | heterogeneous FCN agents | a mix of value, trend and noise | the agent's expected price |
| PyMarketSim | ZI agents with private values | random | the estimate plus a private value |
| **MarketClash v1** | zero-intelligence noise traders | random | **the current mid** |

MarketClash v1's noise traders place limit orders uniformly around the mid. Its fundamental traders
redraw a very noisy estimate (sd 30 ticks) at every decision, with no learning. Its market makers
quote around the mid.

**Correction (2026-10-27).** An earlier version of this page said that all three simulators anchor
background liquidity on the fundamental, and that the lack of such anchoring causes v1's trending
returns. ABIDES does not fit that description: its value agents price relative to the book, its
market makers quote around the mid, and its own validation also failed absence of autocorrelation
([`validation-review.md`](validation-review.md)).

The step-0 diagnostics ([`results/diagnostics-v1.md`](../results/diagnostics-v1.md)) locate the trend
in two places:
- news reaches the price slowly;
- resting liquidity follows the mid.

The ad-hoc fix of the calibration attempt (anchoring the two market makers on value) addresses the
second, but is not a standard design and is not recommended.

Two more lessons:
- **Measurement.** PAMS measures on one long session with trade-by-trade returns; Get Real compares
  one-minute returns to historical data. MarketClash's 1,000-step independent days are short for
  persistent clustering, and the protocol has to state this.
- **Expectations.** Established models reproduce heavy tails and volatility clustering, but often
  not the absence of autocorrelation, the volume–volatility correlation or intraday patterns.
  Validation should report which facts a faithful implementation reproduces, not tune until all pass.

## Options

1. **ABIDES-style population**, a scaled RMSC04 mapped onto MarketClash's step model:
   - noise takers that trade once per day;
   - value agents with Bayesian estimates;
   - adaptive market makers;
   - moving-average momentum agents.

   It is the background most familiar to ML reviewers, and each of the five v1 trader types has a
   counterpart. The arrival rates need mapping from ABIDES's per-day counts to steps.
2. **FCN population** (Chiarella & Iori, as in PAMS), implemented from the paper with the published
   parameters. It has the strongest evidence for endogenous fat tails and clustering, and is simple.
3. **Wellman ZI with private values (plus HBL)**. It makes the manipulation experiments (RQ2)
   directly comparable to the spoofing literature.

Two of these used side by side would also give the cross-environment check of RQ3 inside one engine.
