# Four coding agents, three competitive development rounds

**Correction: the ETF results expose an implementation bug involving unsupported asset/basket counts. For market-regime stability, use the [same-contract retest](../../2026-11-18-pair-regime-retest/report/TA-BRIEF.md).**

Two DeepSeek v4 Flash agents and two v4.1 Flash agents started with the same no-op program. Each received public rules, its own code and the previous round's scores. Each round they returned complete Python programs, then competed together for 16 simulated days. All 12 submissions produced new runnable code. No model weights were updated.

![Competitive development](development.png)

After three rounds, we froze the programs and tested each independently against background traders: two convertible assets (A ↔ B), or an ETF basket (A+B ↔ F), each with 500 or 1,000 steps per day. Every cell below averages 32 held-out days.

| Program | Pair / 500 | Pair / 1000 | ETF / 500 | ETF / 1000 |
|---|---:|---:|---:|---:|
| v4-1 | $-15.02 | $-29.95 | $-16.03 | $-30.72 |
| v4-2 | $+258.16 | $+1532.28 | $+0.00 | $+0.00 |
| v41-1 | $-24.49 | $+28.27 | $-253.22 | $-504.67 |
| v41-2 | $+6.07 | $+8.76 | $+0.00 | $+0.00 |

![Frozen-program transfer](transfer.png)

The two zero-return ETF programs placed no orders: v4-2 explicitly returns an empty action list unless there are exactly two symbols; v41-2 skips conversions with more than one basket component. Thus a high rank against losing programs can hide complete inactivity.

These ETF runs are retained as a compatibility diagnostic. The corrected comparison keeps two interchangeable assets and varies volatility or background order frequency.

Training: 2m 4s. Training plus primary evaluation: 9m 26s. 12 successful model requests; $0.0100 API-reported cost for this run. All development and test runs had zero runtime errors and timeouts. Earlier failed terminal-agent attempts are recorded separately.

[Full results, intervals and activity](README.md) · [Protocol](../protocol.md) · [Every saved program](programs.zip)

## Saved code on identical held-out days

![Fixed-day progress](matched-progress.png)
