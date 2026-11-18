# Four market regimes, identical trading rules

**v4-2 ranks first in all four regimes.**

Two DeepSeek v4 Flash agents and two v4.1 Flash agents developed trading programs over three competitive rounds. These four programs are now frozen. Every market uses the same two assets A and B, 1:1 conversion, fixed fee, position limits and fundamental settlement. Only volatility or background noise-order frequency changes. Each cell averages the same 32 held-out seeds, 1,000 steps per day.

| Program | Original | Lower volatility | Higher volatility | Fewer noise orders |
|---|---:|---:|---:|---:|
| v4-1 | $-29.95 | $-26.17 | $-45.83 | $-23.56 |
| v4-2 | $+1532.28 | $+1587.92 | $+1510.41 | $+1292.50 |
| v41-1 | $+28.27 | $+106.96 | $-134.47 | $-122.44 |
| v41-2 | $+8.76 | $+7.04 | $+20.66 | $+4.77 |

![Mean daily returns and intervals](returns.png)

![Ranks](ranks.png)

Every program traded in every regime: True. Runtime errors: 0; timeouts: 0. No new model calls. Original-market data are reused exactly; 384 new simulated days evaluate the three additional regimes.

The earlier ETF comparison exposed an implementation bug (unsupported asset/basket counts). This report replaces it with a comparison within the programs' shared two-asset contract.

[Detailed results and activity](README.md) · [Fixed protocol](../protocol.md)
