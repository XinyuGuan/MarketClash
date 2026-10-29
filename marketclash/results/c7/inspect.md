# Tournament check: `PvpTournament.MarketClash.r15.s50.p2.deepseek-v4-flash.deepseek-v4.1-flash.261028194208`

## Checks

- pass: rounds completed: 16 of 16 (round 0 plus 15)
- pass: round seeds are distinct, hashed from the tournament seed and in [1e9, 2e9): [1016988475, 1727947546, 1926848501, 1879832784, 1632507685, 1647244021, 1611514911, 1176734500, 1678964510, 1568520961, 1416671608, 1800143797, 1754163640, 1410220748, 1684007853]
- pass: every round with valid submissions played 50 days for every player
- pass: submissions validated: 31 of 32; failed: 1, of which validation timeouts: 0
- pass: agent internet cut off: 30 times for 30 finished agent turns (a turn in progress adds 2); failures: 0
- pass: model providers: {'DeepInfra': 900}
- pass: no bot-day lost to a slow start: 0
- info: rounds forfeited by an invalid submission (the bot's own error): 1
  - round 8, deepseek-v4-flash: IndexError: list index out of range
- info: bot timeouts (0.05 s per step): {'deepseek-v4-flash': 0, 'deepseek-v4.1-flash': 0}
- info: bot-days disabled (all causes): {'deepseek-v4-flash': 0, 'deepseek-v4.1-flash': 0}

## Rounds

| Round | Winner | deepseek-v4-flash score | deepseek-v4-flash agent | deepseek-v4.1-flash score | deepseek-v4.1-flash agent |
|---|---|---|---|---|---|
| 0 | deepseek-v4-flash | -3.22 | starter code | -3.72 | starter code |
| 1 | deepseek-v4.1-flash | -10.04 | 30 calls, $0.012, LimitsExceeded; 1 files, trader.py +60/-15; 0 timeouts | -1.26 | 30 calls, $0.019, LimitsExceeded; 0 files, trader.py +0/-0; 0 timeouts |
| 2 | deepseek-v4.1-flash | -37.53 | 30 calls, $0.013, LimitsExceeded; 1 files, trader.py +94/-25; 0 timeouts | 21.54 | 30 calls, $0.031, LimitsExceeded; 9 files, trader.py +60/-20; 0 timeouts |
| 3 | deepseek-v4.1-flash | -2.25 | 30 calls, $0.017, LimitsExceeded; 1 files, trader.py +189/-103; 0 timeouts | 15.43 | 30 calls, $0.016, LimitsExceeded; 12 files, trader.py +0/-0; 0 timeouts |
| 4 | deepseek-v4.1-flash | -0.78 | 30 calls, $0.036, LimitsExceeded; 1 files, trader.py +152/-184; 0 timeouts | 1.72 | 30 calls, $0.023, LimitsExceeded; 15 files, trader.py +0/-0; 0 timeouts |
| 5 | deepseek-v4.1-flash | -11.6 | 30 calls, $0.025, LimitsExceeded; 2 files, trader.py +186/-105; 0 timeouts | 15.49 | 30 calls, $0.017, LimitsExceeded; 19 files, trader.py +0/-0; 0 timeouts |
| 6 | deepseek-v4.1-flash | -12.15 | 30 calls, $0.019, LimitsExceeded; 2 files, trader.py +0/-0; 0 timeouts | 14.53 | 30 calls, $0.017, LimitsExceeded; 20 files, trader.py +0/-0; 0 timeouts |
| 7 | deepseek-v4.1-flash | -24.18 | 30 calls, $0.031, LimitsExceeded; 6 files, trader.py +363/-209; 0 timeouts | 12.35 | 30 calls, $0.023, LimitsExceeded; 24 files, trader.py +0/-0; 0 timeouts |
| 8 | deepseek-v4.1-flash | forfeit | 30 calls, $0.036, LimitsExceeded; 6 files, trader.py +203/-342; None timeouts | automatic win | 30 calls, $0.023, LimitsExceeded; 29 files, trader.py +0/-0; None timeouts |
| 9 | deepseek-v4.1-flash | -445.61 | 30 calls, $0.048, LimitsExceeded; 8 files, trader.py +187/-217; 0 timeouts | 238.32 | 30 calls, $0.018, LimitsExceeded; 31 files, trader.py +0/-0; 0 timeouts |
| 10 | deepseek-v4.1-flash | -449.58 | 30 calls, $0.024, LimitsExceeded; 8 files, trader.py +0/-0; 0 timeouts | 236.37 | 30 calls, $0.021, LimitsExceeded; 34 files, trader.py +0/-0; 0 timeouts |
| 11 | deepseek-v4.1-flash | -44.4 | 30 calls, $0.022, LimitsExceeded; 8 files, trader.py +408/-198; 0 timeouts | 30.96 | 30 calls, $0.019, LimitsExceeded; 35 files, trader.py +0/-0; 0 timeouts |
| 12 | deepseek-v4.1-flash | -37.32 | 30 calls, $0.039, LimitsExceeded; 8 files, trader.py +174/-251; 0 timeouts | 18.68 | 30 calls, $0.019, LimitsExceeded; 36 files, trader.py +0/-0; 0 timeouts |
| 13 | deepseek-v4.1-flash | -22.41 | 30 calls, $0.046, LimitsExceeded; 9 files, trader.py +0/-0; 0 timeouts | 21.31 | 30 calls, $0.014, LimitsExceeded; 37 files, trader.py +0/-0; 0 timeouts |
| 14 | deepseek-v4.1-flash | -27.14 | 30 calls, $0.022, LimitsExceeded; 9 files, trader.py +0/-0; 0 timeouts | 38.25 | 30 calls, $0.021, LimitsExceeded; 38 files, trader.py +0/-0; 0 timeouts |
| 15 | deepseek-v4.1-flash | -0.84 | 30 calls, $0.027, LimitsExceeded; 9 files, trader.py +208/-257; 0 timeouts | 14.67 | 30 calls, $0.021, LimitsExceeded; 39 files, trader.py +0/-0; 0 timeouts |

## Totals

- deepseek-v4-flash: 1 round wins; 12,016,504 prompt tokens (81% cached), 214,878 completion tokens, $0.417
- deepseek-v4.1-flash: 15 round wins; 15,792,175 prompt tokens (96% cached), 368,298 completion tokens, $0.303
- total model cost reported by OpenRouter: $0.720
