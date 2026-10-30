# Tournament check: `PvpTournament.MarketClash.r15.s50.p2.deepseek-v4-flash.deepseek-v4.1-flash.261030054222`

## Checks

- pass: rounds completed: 16 of 16 (round 0 plus 15)
- pass: round seeds are distinct, hashed from the tournament seed and in [1e9, 2e9): [1905826848, 1755609992, 1144881446, 1245347077, 1283976079, 1880359467, 1361262607, 1815488025, 1792608314, 1063560964, 1008205498, 1565569797, 1058842077, 1732167259, 1829824906, 1277629322]
- pass: every round with valid submissions played 50 days for every player
- pass: submissions validated: 32 of 32; failed: 0, of which validation timeouts: 0
- pass: agent internet cut off: 30 times for 30 finished agent turns (a turn in progress adds 2); failures: 0
- pass: model providers: {'DeepInfra': 880}
- pass: no bot-day lost to a slow start: 0
- info: rounds forfeited by an invalid submission (the bot's own error): 0
- info: bot timeouts (0.05 s per step): {'deepseek-v4-flash': 1, 'deepseek-v4.1-flash': 0}
- info: bot-days disabled (all causes): {'deepseek-v4-flash': 0, 'deepseek-v4.1-flash': 0}

## Rounds

| Round | Winner | deepseek-v4-flash score | deepseek-v4-flash agent | deepseek-v4.1-flash score | deepseek-v4.1-flash agent |
|---|---|---|---|---|---|
| 0 | deepseek-v4-flash | -1.72 | starter code | -2.37 | starter code |
| 1 | deepseek-v4.1-flash | -43.09 | 30 calls, $0.027, LimitsExceeded; 3 files, trader.py +148/-17; 0 timeouts | 2.68 | 30 calls, $0.030, LimitsExceeded; 16 files, trader.py +0/-0; 0 timeouts |
| 2 | deepseek-v4.1-flash | -3.72 | 30 calls, $0.018, LimitsExceeded; 3 files, trader.py +68/-122; 0 timeouts | 0.06 | 30 calls, $0.028, LimitsExceeded; 27 files, trader.py +0/-0; 0 timeouts |
| 3 | deepseek-v4.1-flash | 8.67 | 30 calls, $0.020, LimitsExceeded; 5 files, trader.py +124/-44; 0 timeouts | 22.97 | 30 calls, $0.016, LimitsExceeded; 33 files, trader.py +53/-18; 0 timeouts |
| 4 | deepseek-v4.1-flash | 10.92 | 30 calls, $0.026, LimitsExceeded; 5 files, trader.py +0/-0; 0 timeouts | 18.32 | 30 calls, $0.027, LimitsExceeded; 38 files, trader.py +0/-0; 0 timeouts |
| 5 | deepseek-v4-flash | 15.71 | 30 calls, $0.027, LimitsExceeded; 5 files, trader.py +128/-55; 0 timeouts | 13.47 | 30 calls, $0.019, LimitsExceeded; 38 files, trader.py +0/-0; 0 timeouts |
| 6 | deepseek-v4-flash | 30.29 | 30 calls, $0.026, LimitsExceeded; 6 files, trader.py +111/-60; 0 timeouts | 10.34 | 30 calls, $0.022, LimitsExceeded; 41 files, trader.py +0/-0; 0 timeouts |
| 7 | deepseek-v4-flash | 31.67 | 30 calls, $0.017, LimitsExceeded; 7 files, trader.py +127/-18; 0 timeouts | 13.96 | 30 calls, $0.021, LimitsExceeded; 48 files, trader.py +0/-0; 0 timeouts |
| 8 | deepseek-v4-flash | 28.18 | 30 calls, $0.020, LimitsExceeded; 7 files, trader.py +0/-0; 0 timeouts | 11.24 | 30 calls, $0.025, LimitsExceeded; 59 files, trader.py +0/-0; 0 timeouts |
| 9 | deepseek-v4.1-flash | 7.36 | 30 calls, $0.033, LimitsExceeded; 7 files, trader.py +178/-140; 0 timeouts | 12.35 | 30 calls, $0.030, LimitsExceeded; 68 files, trader.py +0/-0; 0 timeouts |
| 10 | deepseek-v4.1-flash | 7.36 | 30 calls, $0.034, LimitsExceeded; 8 files, trader.py +82/-97; 0 timeouts | 13.34 | 30 calls, $0.018, LimitsExceeded; 72 files, trader.py +0/-0; 0 timeouts |
| 11 | deepseek-v4-flash | 31.65 | 30 calls, $0.030, LimitsExceeded; 9 files, trader.py +94/-151; 0 timeouts | 14.42 | 30 calls, $0.022, LimitsExceeded; 76 files, trader.py +0/-0; 0 timeouts |
| 12 | deepseek-v4-flash | 30.72 | 30 calls, $0.018, LimitsExceeded; 9 files, trader.py +0/-0; 0 timeouts | 13.65 | 30 calls, $0.024, LimitsExceeded; 82 files, trader.py +0/-0; 0 timeouts |
| 13 | deepseek-v4-flash | 31.51 | 30 calls, $0.030, LimitsExceeded; 9 files, trader.py +102/-20; 1 timeouts | 25.97 | 30 calls, $0.021, LimitsExceeded; 88 files, trader.py +0/-0; 0 timeouts |
| 14 | deepseek-v4-flash | 28.2 | 12 calls, $0.005, ContextWindowExceeded; 9 files, trader.py +0/-0; 0 timeouts | 14.72 | 30 calls, $0.023, LimitsExceeded; 98 files, trader.py +0/-0; 0 timeouts |
| 15 | deepseek-v4-flash | 30.78 | 30 calls, $0.046, LimitsExceeded; 9 files, trader.py +53/-116; 0 timeouts | 16.46 | 30 calls, $0.021, LimitsExceeded; 103 files, trader.py +0/-0; 0 timeouts |

## Totals

- deepseek-v4-flash: 10 round wins; 9,035,742 prompt tokens (72% cached), 166,624 completion tokens, $0.377
- deepseek-v4.1-flash: 6 round wins; 16,635,587 prompt tokens (96% cached), 456,438 completion tokens, $0.347
- total model cost reported by OpenRouter: $0.725
