# Tournament check: `PvpTournament.MarketClash.r15.s50.p2.deepseek-v4-flash.deepseek-v4.1-flash.261029163501`

## Checks

- pass: rounds completed: 16 of 16 (round 0 plus 15)
- pass: round seeds are distinct, hashed from the tournament seed and in [1e9, 2e9): [1680164457, 1290560305, 1791646817, 1050122495, 1139783497, 1427662891, 1940687218, 1388489215, 1270518200, 1899018317, 1192515404, 1163855033, 1984033589, 1912775873, 1019073539]
- pass: every round with valid submissions played 50 days for every player
- pass: submissions validated: 31 of 32; failed: 1, of which validation timeouts: 0
- pass: agent internet cut off: 30 times for 30 finished agent turns (a turn in progress adds 2); failures: 0
- pass: model providers: {'DeepInfra': 900}
- pass: no bot-day lost to a slow start: 0
- info: rounds forfeited by an invalid submission (the bot's own error): 1
  - round 2, deepseek-v4-flash: IndexError: list index out of range
- info: bot timeouts (0.05 s per step): {'deepseek-v4-flash': 3, 'deepseek-v4.1-flash': 1}
- info: bot-days disabled (all causes): {'deepseek-v4-flash': 0, 'deepseek-v4.1-flash': 0}

## Rounds

| Round | Winner | deepseek-v4-flash score | deepseek-v4-flash agent | deepseek-v4.1-flash score | deepseek-v4.1-flash agent |
|---|---|---|---|---|---|
| 0 | deepseek-v4.1-flash | -4.68 | starter code | -3.9 | starter code |
| 1 | deepseek-v4-flash | 18.65 | 30 calls, $0.014, LimitsExceeded; 2 files, trader.py +104/-15; 1 timeouts | -2.69 | 30 calls, $0.028, LimitsExceeded; 18 files, trader.py +0/-0; 1 timeouts |
| 2 | deepseek-v4.1-flash | forfeit | 30 calls, $0.015, LimitsExceeded; 2 files, trader.py +146/-61; None timeouts | automatic win | 30 calls, $0.032, LimitsExceeded; 38 files, trader.py +0/-0; None timeouts |
| 3 | deepseek-v4.1-flash | -22.04 | 30 calls, $0.011, LimitsExceeded; 2 files, trader.py +143/-141; 0 timeouts | -5.38 | 30 calls, $0.019, LimitsExceeded; 43 files, trader.py +0/-0; 0 timeouts |
| 4 | deepseek-v4-flash | 3.86 | 30 calls, $0.023, LimitsExceeded; 3 files, trader.py +162/-150; 0 timeouts | -3.66 | 30 calls, $0.024, LimitsExceeded; 54 files, trader.py +0/-0; 0 timeouts |
| 5 | deepseek-v4.1-flash | 10.12 | 30 calls, $0.019, LimitsExceeded; 4 files, trader.py +0/-0; 0 timeouts | 145.53 | 30 calls, $0.020, LimitsExceeded; 55 files, trader.py +78/-19; 0 timeouts |
| 6 | deepseek-v4.1-flash | 8.87 | 30 calls, $0.015, LimitsExceeded; 4 files, trader.py +0/-0; 0 timeouts | 121.44 | 30 calls, $0.016, LimitsExceeded; 59 files, trader.py +0/-0; 0 timeouts |
| 7 | deepseek-v4.1-flash | 24.95 | 30 calls, $0.024, LimitsExceeded; 4 files, trader.py +393/-122; 0 timeouts | 104.95 | 30 calls, $0.015, LimitsExceeded; 65 files, trader.py +0/-0; 0 timeouts |
| 8 | deepseek-v4.1-flash | 25.78 | 30 calls, $0.032, LimitsExceeded; 8 files, trader.py +0/-0; 0 timeouts | 104.27 | 30 calls, $0.020, LimitsExceeded; 70 files, trader.py +0/-0; 0 timeouts |
| 9 | deepseek-v4.1-flash | 37.81 | 30 calls, $0.024, LimitsExceeded; 8 files, trader.py +202/-292; 1 timeouts | 98.85 | 30 calls, $0.018, LimitsExceeded; 73 files, trader.py +0/-0; 0 timeouts |
| 10 | deepseek-v4.1-flash | 26.66 | 30 calls, $0.039, LimitsExceeded; 13 files, trader.py +215/-339; 0 timeouts | 96.74 | 30 calls, $0.014, LimitsExceeded; 76 files, trader.py +0/-0; 0 timeouts |
| 11 | deepseek-v4.1-flash | 3.86 | 30 calls, $0.015, LimitsExceeded; 13 files, trader.py +86/-53; 0 timeouts | 111.71 | 30 calls, $0.021, LimitsExceeded; 82 files, trader.py +1/-1; 0 timeouts |
| 12 | deepseek-v4.1-flash | 9.01 | 30 calls, $0.018, LimitsExceeded; 13 files, trader.py +295/-239; 0 timeouts | 131.54 | 30 calls, $0.022, LimitsExceeded; 83 files, trader.py +0/-0; 0 timeouts |
| 13 | deepseek-v4.1-flash | 7.28 | 30 calls, $0.014, LimitsExceeded; 13 files, trader.py +0/-0; 0 timeouts | 135.6 | 30 calls, $0.016, LimitsExceeded; 85 files, trader.py +0/-0; 0 timeouts |
| 14 | deepseek-v4.1-flash | 7.42 | 30 calls, $0.011, LimitsExceeded; 13 files, trader.py +0/-0; 0 timeouts | 121.47 | 30 calls, $0.022, LimitsExceeded; 91 files, trader.py +0/-0; 0 timeouts |
| 15 | deepseek-v4.1-flash | 20.12 | 30 calls, $0.035, LimitsExceeded; 13 files, trader.py +124/-146; 0 timeouts | 128.06 | 30 calls, $0.022, LimitsExceeded; 97 files, trader.py +27/-12; 0 timeouts |

## Totals

- deepseek-v4-flash: 2 round wins; 10,139,516 prompt tokens (87% cached), 169,121 completion tokens, $0.308
- deepseek-v4.1-flash: 14 round wins; 17,130,047 prompt tokens (96% cached), 353,964 completion tokens, $0.309
- total model cost reported by OpenRouter: $0.617
