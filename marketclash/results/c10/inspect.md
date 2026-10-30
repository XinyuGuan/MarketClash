# Tournament check: `PvpTournament.MarketClash.r15.s50.p2.deepseek-v4-flash.deepseek-v4.1-flash.261029233726`

## Checks

- pass: rounds completed: 16 of 16 (round 0 plus 15)
- pass: round seeds are distinct, hashed from the tournament seed and in [1e9, 2e9): [1863657548, 1099893673, 1709449700, 1997804850, 1068164954, 1703606412, 1717805145, 1044101237, 1371364193, 1276471275, 1898799545, 1146009563, 1812869287, 1488629486, 1712379749, 1076762905]
- pass: every round with valid submissions played 50 days for every player
- pass: submissions validated: 32 of 32; failed: 0, of which validation timeouts: 0
- pass: agent internet cut off: 30 times for 30 finished agent turns (a turn in progress adds 2); failures: 0
- pass: model providers: {'DeepInfra': 879}
- pass: no bot-day lost to a slow start: 0
- info: rounds forfeited by an invalid submission (the bot's own error): 0
- info: bot timeouts (0.05 s per step): {'deepseek-v4-flash': 0, 'deepseek-v4.1-flash': 1}
- info: bot-days disabled (all causes): {'deepseek-v4-flash': 0, 'deepseek-v4.1-flash': 0}

## Rounds

| Round | Winner | deepseek-v4-flash score | deepseek-v4-flash agent | deepseek-v4.1-flash score | deepseek-v4.1-flash agent |
|---|---|---|---|---|---|
| 0 | deepseek-v4-flash | 5.04 | starter code | 5.02 | starter code |
| 1 | deepseek-v4.1-flash | 0.7 | 30 calls, $0.020, LimitsExceeded; 2 files, trader.py +85/-15; 0 timeouts | 1.04 | 30 calls, $0.017, LimitsExceeded; 2 files, trader.py +0/-0; 0 timeouts |
| 2 | deepseek-v4.1-flash | -3.49 | 30 calls, $0.017, LimitsExceeded; 2 files, trader.py +68/-34; 0 timeouts | 6.31 | 30 calls, $0.025, LimitsExceeded; 13 files, trader.py +0/-0; 0 timeouts |
| 3 | deepseek-v4.1-flash | -4.76 | 30 calls, $0.019, LimitsExceeded; 2 files, trader.py +0/-0; 0 timeouts | 4.19 | 30 calls, $0.025, LimitsExceeded; 18 files, trader.py +0/-0; 0 timeouts |
| 4 | deepseek-v4.1-flash | -1.85 | 30 calls, $0.022, LimitsExceeded; 2 files, trader.py +39/-110; 0 timeouts | 4.72 | 30 calls, $0.022, LimitsExceeded; 22 files, trader.py +0/-0; 0 timeouts |
| 5 | deepseek-v4.1-flash | -2.29 | 30 calls, $0.011, LimitsExceeded; 2 files, trader.py +0/-0; 0 timeouts | 2.24 | 30 calls, $0.023, LimitsExceeded; 25 files, trader.py +0/-0; 0 timeouts |
| 6 | deepseek-v4.1-flash | -1.92 | 9 calls, $0.087, Submitted; 4 files, trader.py +0/-0; 0 timeouts | 5.17 | 30 calls, $0.023, LimitsExceeded; 27 files, trader.py +0/-0; 0 timeouts |
| 7 | deepseek-v4.1-flash | -2.82 | 30 calls, $0.009, LimitsExceeded; 4 files, trader.py +0/-0; 0 timeouts | 22.83 | 30 calls, $0.020, LimitsExceeded; 30 files, trader.py +74/-15; 0 timeouts |
| 8 | deepseek-v4.1-flash | -8.94 | 30 calls, $0.018, LimitsExceeded; 4 files, trader.py +45/-35; 0 timeouts | 27.65 | 30 calls, $0.027, LimitsExceeded; 35 files, trader.py +0/-0; 0 timeouts |
| 9 | deepseek-v4.1-flash | -11.47 | 30 calls, $0.023, LimitsExceeded; 8 files, trader.py +0/-0; 0 timeouts | 25.73 | 30 calls, $0.024, LimitsExceeded; 37 files, trader.py +0/-0; 0 timeouts |
| 10 | deepseek-v4.1-flash | -9.3 | 30 calls, $0.023, LimitsExceeded; 9 files, trader.py +0/-0; 0 timeouts | 25.03 | 30 calls, $0.026, LimitsExceeded; 40 files, trader.py +0/-0; 0 timeouts |
| 11 | deepseek-v4-flash | 14.18 | 30 calls, $0.019, LimitsExceeded; 9 files, trader.py +75/-40; 0 timeouts | 8.58 | 30 calls, $0.015, LimitsExceeded; 48 files, trader.py +0/-0; 0 timeouts |
| 12 | deepseek-v4-flash | 16.94 | 30 calls, $0.020, LimitsExceeded; 13 files, trader.py +0/-0; 0 timeouts | 8.6 | 30 calls, $0.022, LimitsExceeded; 57 files, trader.py +0/-0; 0 timeouts |
| 13 | deepseek-v4-flash | 15.09 | 30 calls, $0.020, LimitsExceeded; 18 files, trader.py +0/-0; 0 timeouts | 7.92 | 30 calls, $0.022, LimitsExceeded; 58 files, trader.py +0/-0; 0 timeouts |
| 14 | deepseek-v4-flash | 15.98 | 30 calls, $0.019, LimitsExceeded; 21 files, trader.py +0/-0; 0 timeouts | 5.79 | 30 calls, $0.017, LimitsExceeded; 61 files, trader.py +0/-0; 0 timeouts |
| 15 | deepseek-v4-flash | 13.1 | 30 calls, $0.023, LimitsExceeded; 21 files, trader.py +0/-0; 0 timeouts | 6.41 | 30 calls, $0.023, LimitsExceeded; 67 files, trader.py +0/-0; 1 timeouts |

## Totals

- deepseek-v4-flash: 6 round wins; 12,631,059 prompt tokens (89% cached), 122,821 completion tokens, $0.351
- deepseek-v4.1-flash: 10 round wins; 17,958,326 prompt tokens (96% cached), 394,393 completion tokens, $0.332
- total model cost reported by OpenRouter: $0.683
