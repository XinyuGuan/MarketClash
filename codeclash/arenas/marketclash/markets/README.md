# Market versions

Each file is a set of market parameters for `run_market.py --market-params @<file>` (or the arena's
`market_params`). Scorecards come from the validation protocol (`marketclash/doc/validation-protocol.md`).

| Version | Parameters | What it is | Scorecard |
|---|---|---|---|
| v1 | the engine's defaults (no file) | The market of the C6 tournament | validation block 0: [`scorecard-v1.md`](../../../../marketclash/results/scorecard-v1.md) |
| v2 | [`v2.json`](v2.json) | v1 + P1 + P5 (see below) | validation block 1: [`scorecard-v2.md`](../../../../marketclash/results/scorecard-v2.md) |

v2 makes two changes to v1:
- **P1.** The market makers quote around a belief that moves only with the unexpected part of the
  net taker flow (θ = 0.8105 ticks per share, ρ = 0.1364). Both values were fitted in the v2 market
  on development seeds.
- **P5.** The fundamental does not revert within the day (κ = 0).

Proposals and development results are in `marketclash/doc/proposals/` and `marketclash/results/`.
