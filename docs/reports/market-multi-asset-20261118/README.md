# Multi-asset implementation and verification · 2026-11-18

Implemented the agreed v2.1 checklist on `codex/market-multi-asset-20261118`, based on `92bb46e`.

## What changed

Two opt-in markets share the existing matching and sandbox components:

| Market | Contract | Conversion fee | Bot position limits |
|---|---|---|---|
| `multi-pair-v1` | A and equivalent B | 10 ticks per batch | ±30 per asset, including resting orders |
| `multi-basket-v1` | A + B ↔ F | 10 ticks per batch | ±30 per asset, including resting orders |

`MultiAssetTradingDay` and `MultiAssetAccount` are independent of the original single-asset classes.
Conversions allow short inventory, check every affected symbol and both pending-order directions,
and update the trader and clearing account atomically. A fee is charged only on success. The first
version supports unit=1 integer baskets. Independent values advance once per step; derived closing
fundamental marks are computed from rounded component marks.

The arena selects the multi-asset workspace, validation observation and versioned Docker image.
The analysis tools select matching references, reconstruct the correct starter, preserve steps,
settlement and RNG mode, and retain the established 0.5-second evaluation timeout separately from
the original tournament timeout. The default arena remains single-asset.

Rules: [agent README](../../../codeclash/arenas/marketclash/runtime/multi/README.md).
Criteria: [task validation v1](../../../marketclash/doc/multi-asset-validation-v1.md).
Design baseline: [checklist v2.1](../../plans/marketclash-multi-asset-checklist-v2.1.md).

## Verification

- 177 relevant tests passed; six existing opt-in social-experiment Docker tests skipped.
- The 35 new tests cover conversion/fees, failed-conversion atomicity, reservations, short inventory,
  ID ownership, expected cancel rejection, linked values, integer settlement, deterministic inputs,
  private observations, actual reference cycles, runner/arena/config integration and reconstruction.
- Three single-asset days (seeds 19–21, 300 steps, two original starter bots, 0.5s timeout) produced
  byte-identical day JSON with the old and new runtimes. Existing legacy hash fixtures also passed.
- Full CodeClash dummy tournament: two agents, initial round plus two development rounds, two
  100-step days per round, real Docker workspace and submission validation. Each agent made 200
  decisions per round, with no errors or timeouts. The idle starters correctly tied at zero.
- Additional Docker ETF run: four fixed references, two 200-step days, no errors/timeouts/rejections,
  with exact integer account conservation. This exercised the unprivileged policy processes.
- C11's historical 13-version replay was not run: original C11 logs are absent from this checkout.

The original single-asset engine files and social-experiment sources are unchanged. The frozen
social experiment remains on `codex/market-social-experiment-20261113` at `92bb46e`; its image tags
and hash guards were preserved. Exact image IDs and the original runtime hash are in the criteria
file. New development uses `codeclash/marketclash:multi-v1`.

## Fixed-policy engineering sample

Both markets: eight days, seeds 5,000,000–5,000,007, 1,000 steps, four references together, 0.5s
per decision. This checks the environment and reference programs; no LLM was called.
All 16 days conserved cash, per-asset positions and marked PnL including clearing. Every policy
had zero errors, timeouts and rejected actions.

| Metric | Pair | ETF basket |
|---|---:|---:|
| Steps with a positive executable-depth snapshot opportunity | 810 / 8,000 | 1,002 / 8,000 |
| Largest selected snapshot batch | 10 | 10 |
| Successful reference-arbitrage conversions | 413 | 407 |
| Conversion-containing excursions returning to zero inventory | 413 | 407 |

Opportunities include the fixed fee for the whole batch and available quantities; they exclude
self-quotes. Persistent quotes are not summed across time as independent capacity. Execution can
occur after the quoted opportunity changes.

Mean daily PnL in dollars, with day-bootstrap 95% intervals:

| Reference | Pair | ETF basket |
|---|---:|---:|
| Idle | 0.0000 [0, 0] | 0.0000 [0, 0] |
| Market maker | −2.4475 [−8.4713, 3.7675] | −2.0863 [−13.1338, 9.4112] |
| Arbitrage | 4.1338 [2.9425, 5.6175] | −0.8550 [−3.1088, 1.5075] |
| Momentum | 4.0788 [−14.0612, 22.8413] | 10.6687 [−26.4537, 46.3925] |

Reference returns are descriptive, not acceptance thresholds. The ETF reference completes the
conversion cycle but faces price movement across its acquisition, conversion and sale steps.
Machine-readable results: [pair](pair-scorecard.json), [basket](basket-scorecard.json).

## Commands

Run from the repository root, after installing the development dependencies:

```bash
.venv/bin/python -m pytest tests/arenas/test_marketclash*.py tests/experiments -q

docker build -t codeclash/marketclash:multi-v1 \
  -f codeclash/arenas/marketclash/MarketClash.Dockerfile .

.venv/bin/codeclash run configs/test/marketclash_multi.yaml --cleanup \
  --output-dir logs/market-multi-docker-smoke

.venv/bin/python codeclash/arenas/marketclash/tools/multi_asset_check.py \
  --market multi-pair-v1 --out logs/market-multi-check/pair
.venv/bin/python codeclash/arenas/marketclash/tools/multi_asset_check.py \
  --market multi-basket-v1 --out logs/market-multi-check/basket

docker run --rm --network none \
  -v "$PWD/codeclash/arenas/marketclash:/mc:ro" \
  codeclash/marketclash:multi-v1 python /mc/tools/multi_asset_check.py \
  --market multi-basket-v1 --days 2 --steps 200 --out /tmp/multi-basket-check
```

The two-model, five-round configuration is `configs/pvp/MarketClashMulti__deepseek.yaml`.
It is prepared for subsequent LLM experiments and was not launched during implementation.
Change `game.market` to `multi-basket-v1` to use the ETF task.

Background arbitrage, liquidation rules, full attribution and multi-asset held-out generators remain
outside this implementation, as agreed. The original single-asset panel and protocols remain intact.
