# C6 Tournament: DeepSeek V4 Flash vs V4.1 Flash

First MarketClash tournament with real models (checklist item C6 in
[`doc/v1-checkpoint.md`](../doc/v1-checkpoint.md); interpreted in DEVLOG entry 009).

## Run

| | |
|---|---|
| Config | `configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50.yaml` (sha256 `a4af9264…`) |
| Code | commit `4e51de7`; arena image `sha256:b7f124e0…` |
| Setup | 15 rounds plus round 0, 50 trading days × 1,000 steps per round, mini-SWE-agent with 30 steps per round, agent internet cut off during edits |
| Models | `deepseek/deepseek-v4-flash` and `deepseek/deepseek-v4.1-flash` via OpenRouter, both pinned to `deepinfra/fp8` |
| Time | 2026-10-27 14:35–18:22 UTC (3 h 47 min) |
| Cost | $0.885 reported per call by OpenRouter; this key's total including four aborted attempts: $1.107 |
| Logs | local `logs/c6/` (73 MB) and `logs/c6-aborted-*`; archive `logs/c6-logs-2026-10-27.tar.gz` (26 MB, sha256 `9789845e…bf9611`) |

The four aborted attempts and the fixes they led to are in DEVLOG entry 008.

Progress evaluation of every bot version on held-out days: [`c6-progress.md`](c6-progress.md) (DEVLOG entry 010).

## Checks

- pass: rounds completed: 16 of 16 (round 0 plus 15)
- pass: round seeds are distinct, hashed from the tournament seed and in [1e9, 2e9): [1438799327, 1807139738, 1249180172, 1235527087, 1462556450, 1900589581, 1470600908, 1789498008, 1467246305, 1318108831, 1213781913, 1940402369, 1352544035, 1414790678, 1087329253, 1653168584]
- pass: every round played 50 days for every player
- pass: submissions validated: 32 of 32; failed: 0
- pass: agent internet cut off: 30 times for 30 finished agent turns (a turn in progress adds 2); failures: 0
- pass: model providers: {'DeepInfra': 893}
- pass: no bot-day lost to a slow start: 0
- info: bot timeouts (0.05 s per step): {'deepseek-v4-flash': 7, 'deepseek-v4.1-flash': 2}
- info: bot-days disabled (all causes): {'deepseek-v4-flash': 50, 'deepseek-v4.1-flash': 0}
  - deepseek-v4-flash: 50 days, NameError

## Rounds

| Round | Winner | deepseek-v4-flash score | deepseek-v4-flash agent | deepseek-v4.1-flash score | deepseek-v4.1-flash agent |
|---|---|---|---|---|---|
| 0 | deepseek-v4-flash | 5.54 | starter code | 5.25 | starter code |
| 1 | deepseek-v4.1-flash | 2.46 | 30 calls, $0.025, LimitsExceeded; 1 files, trader.py +22/-10; 0 timeouts | 4.39 | 30 calls, $0.023, LimitsExceeded; 6 files, trader.py +0/-0; 0 timeouts |
| 2 | deepseek-v4-flash | 7.76 | 30 calls, $0.018, LimitsExceeded; 4 files, trader.py +172/-18; 1 timeouts | 5.63 | 30 calls, $0.021, LimitsExceeded; 12 files, trader.py +0/-0; 1 timeouts |
| 3 | deepseek-v4.1-flash | -5.22 | 30 calls, $0.025, LimitsExceeded; 4 files, trader.py +192/-148; 1 timeouts | 6.94 | 30 calls, $0.016, LimitsExceeded; 15 files, trader.py +68/-17; 0 timeouts |
| 4 | deepseek-v4.1-flash | 9.76 | 23 calls, $0.166, Submitted; 5 files, trader.py +21/-140; 0 timeouts | 18.31 | 30 calls, $0.021, LimitsExceeded; 16 files, trader.py +29/-21; 0 timeouts |
| 5 | deepseek-v4.1-flash | 8.85 | 30 calls, $0.034, LimitsExceeded; 5 files, trader.py +204/-45; 1 timeouts | 13.99 | 30 calls, $0.021, LimitsExceeded; 18 files, trader.py +0/-0; 1 timeouts |
| 6 | deepseek-v4.1-flash | 11.78 | 30 calls, $0.026, LimitsExceeded; 5 files, trader.py +175/-231; 0 timeouts | 12.5 | 30 calls, $0.016, LimitsExceeded; 19 files, trader.py +0/-0; 0 timeouts |
| 7 | deepseek-v4.1-flash | 12.48 | 30 calls, $0.022, LimitsExceeded; 5 files, trader.py +205/-72; 0 timeouts | 14.88 | 30 calls, $0.020, LimitsExceeded; 19 files, trader.py +0/-0; 0 timeouts |
| 8 | deepseek-v4-flash | 15.84 | 30 calls, $0.035, LimitsExceeded; 5 files, trader.py +79/-90; 0 timeouts | 13.15 | 30 calls, $0.023, LimitsExceeded; 28 files, trader.py +0/-0; 0 timeouts |
| 9 | deepseek-v4-flash | 17.87 | 30 calls, $0.039, LimitsExceeded; 6 files, trader.py +97/-90; 0 timeouts | 12.8 | 30 calls, $0.021, LimitsExceeded; 30 files, trader.py +0/-0; 0 timeouts |
| 10 | deepseek-v4-flash | 16.18 | 30 calls, $0.037, LimitsExceeded; 7 files, trader.py +122/-47; 0 timeouts | 14.53 | 30 calls, $0.024, LimitsExceeded; 32 files, trader.py +0/-0; 0 timeouts |
| 11 | deepseek-v4.1-flash | 13.12 | 30 calls, $0.023, Submitted; 8 files, trader.py +113/-62; 0 timeouts | 17.16 | 30 calls, $0.017, LimitsExceeded; 39 files, trader.py +0/-0; 0 timeouts |
| 12 | deepseek-v4-flash | 17.45 | 30 calls, $0.031, LimitsExceeded; 9 files, trader.py +221/-64; 1 timeouts | 15.81 | 30 calls, $0.019, LimitsExceeded; 45 files, trader.py +0/-0; 0 timeouts |
| 13 | deepseek-v4-flash | 18.17 | 30 calls, $0.028, LimitsExceeded; 10 files, trader.py +130/-144; 0 timeouts | 13.89 | 30 calls, $0.015, LimitsExceeded; 50 files, trader.py +0/-0; 0 timeouts |
| 14 | deepseek-v4.1-flash | 10.75 | 30 calls, $0.049, LimitsExceeded; 11 files, trader.py +144/-81; 0 timeouts | 15.83 | 30 calls, $0.022, LimitsExceeded; 56 files, trader.py +0/-0; 0 timeouts |
| 15 | deepseek-v4.1-flash | 10.01 | 30 calls, $0.032, LimitsExceeded; 12 files, trader.py +0/-0; 3 timeouts | 15.27 | 30 calls, $0.015, LimitsExceeded; 62 files, trader.py +0/-0; 0 timeouts |

## Totals

- deepseek-v4-flash: 7 round wins; 15,751,105 prompt tokens (77% cached), 243,007 completion tokens, $0.590
- deepseek-v4.1-flash: 9 round wins; 15,122,431 prompt tokens (97% cached), 383,458 completion tokens, $0.295
- total model cost reported by OpenRouter: $0.885
