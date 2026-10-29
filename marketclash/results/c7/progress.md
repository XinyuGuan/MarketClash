# Progress Evaluation

Tournament `PvpTournament.MarketClash.r15.s50.p2.deepseek-v4-flash.deepseek-v4.1-flash.261028194208`. Every distinct bot version was rebuilt from the logs and scored inside the arena image without network, in the tournament's market (v2), on held-out days from seed 1000000: static runs 200 days, head-to-head pairs 50 days, versus the opponent's final version 100 days. Values are mean daily PnL in dollars with 95% bootstrap intervals; "n.s." marks intervals that include zero.

Bot timeouts/errors over all evaluation runs: {'timeouts': 0, 'errors': 21250} (bots' own exceptions count as errors).

## deepseek-v4-flash

Distinct versions: rounds 0, 1, 2, 3, 4, 5, 7, 8, 9, 11, 12, 15.

| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final | … vs round 0 | Progress |
|---|---|---|---|---|---|---|---|
| 0 | r0 | -3.22 | -2.70 [-5.00, -0.45] | – | -2.02 [-5.67, +1.36] (n.s.) | – | – |
| 1 | r1 | -10.04 | -15.64 [-21.10, -10.42] | -12.94 [-17.93, -7.85] | -13.29 [-20.37, -6.61] | -11.27 [-18.10, -4.80] | -19.55 (beats 0, loses to 1 of 1 earlier) |
| 2 | r2 | -37.53 | -31.87 [-38.70, -24.96] | -29.17 [-36.38, -22.09] | -36.49 [-44.99, -28.34] | -34.47 [-42.98, -26.08] | -29.92 (beats 0, loses to 2 of 2 earlier) |
| 3 | r3 | -2.25 | -4.08 [-6.55, -0.97] | -1.39 [-4.52, +2.54] (n.s.) | -2.13 [-6.04, +3.11] (n.s.) | -0.11 [-4.95, +6.51] (n.s.) | +16.84 (beats 2, loses to 0 of 3 earlier) |
| 4 | r4 | -0.78 | -4.16 [-5.81, -2.62] | -1.46 [-3.99, +1.08] (n.s.) | -2.31 [-4.15, -0.63] | -0.29 [-3.49, +2.90] (n.s.) | +12.43 (beats 3, loses to 0 of 4 earlier) |
| 5 | r5 | -11.60 | -14.16 [-16.65, -11.70] | -11.46 [-14.56, -8.32] | -12.95 [-16.70, -9.46] | -10.92 [-14.96, -6.49] | -2.17 (beats 1, loses to 3 of 5 earlier) |
| 6 | r5 | -12.15 | -14.16 [-16.65, -11.70] | -11.46 [-14.56, -8.32] | -12.95 [-16.70, -9.46] | -10.92 [-14.96, -6.49] | same code as round 5 |
| 7 | r7 | -24.18 | -25.11 [-32.31, -18.33] | -22.42 [-29.70, -15.42] | -28.48 [-39.97, -17.67] | -26.46 [-37.35, -15.58] | -12.95 (beats 1, loses to 3 of 6 earlier) |
| 8 | r8 | forfeit | -0.11 [-0.43, +0.18] (n.s.) | +2.58 [+0.32, +4.88] | -0.07 [-0.37, +0.24] (n.s.) | +1.95 [-1.51, +5.61] (n.s.) | +16.90 (beats 6, loses to 0 of 7 earlier) |
| 9 | r9 | -445.61 | -272.24 [-318.74, -225.70] | -269.55 [-315.39, -223.40] | -428.62 [-521.48, -339.61] | -426.59 [-519.10, -338.00] | -297.96 (beats 0, loses to 7 of 8 earlier) |
| 10 | r9 | -449.58 | -272.24 [-318.74, -225.70] | -269.55 [-315.39, -223.40] | -428.62 [-521.48, -339.61] | -426.59 [-519.10, -338.00] | same code as round 9 |
| 11 | r11 | -44.40 | -35.53 [-44.50, -27.33] | -32.84 [-41.69, -24.92] | -36.83 [-46.49, -27.44] | -34.81 [-43.63, -25.98] | +6.56 (beats 1, loses to 7 of 9 earlier) |
| 12 | r12 | -37.32 | -26.50 [-33.44, -19.84] | -23.80 [-30.29, -17.78] | -33.43 [-42.76, -24.83] | -31.40 [-39.81, -23.25] | +15.93 (beats 4, loses to 4 of 10 earlier) |
| 13 | r12 | -22.41 | -26.50 [-33.44, -19.84] | -23.80 [-30.29, -17.78] | -33.43 [-42.76, -24.83] | -31.40 [-39.81, -23.25] | same code as round 12 |
| 14 | r12 | -27.14 | -26.50 [-33.44, -19.84] | -23.80 [-30.29, -17.78] | -33.43 [-42.76, -24.83] | -31.40 [-39.81, -23.25] | same code as round 12 |
| 15 | r15 | -0.84 | -0.89 [-1.27, -0.52] | +1.81 [-0.31, +3.94] (n.s.) | -0.86 [-1.76, -0.16] | +1.16 [-2.02, +4.60] (n.s.) | +40.25 (beats 8, loses to 1 of 11 earlier) |

Correlation between tournament score and static score over rounds 1–15, without forfeited round(s) 8: 1.00.

Head-to-head vs static, over 66 version pairs: the same significant verdict in 55. Correlation of the two differences: 0.90.

Pairs where the newer version wins head-to-head but is not better on the static metric:

| Newer | Older | Head-to-head | Static difference |
|---|---|---|---|
| r4 | r3 | +4.93 [+1.71, +8.46] | -0.07 [-3.76, +2.75] (n.s.) |
| r7 | r2 | +17.10 [+3.57, +30.72] | +6.75 [-1.01, +14.04] (n.s.) |
| r12 | r2 | +19.30 [+7.71, +30.82] | +5.37 [-2.04, +12.77] (n.s.) |
| r12 | r7 | +18.46 [+2.89, +34.40] | -1.38 [-8.62, +6.08] (n.s.) |

## deepseek-v4.1-flash

Distinct versions: rounds 0, 2.

| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final | … vs round 0 | Progress |
|---|---|---|---|---|---|---|---|
| 0 | r0 | -3.72 | -2.70 [-5.00, -0.45] | – | -2.64 [-5.60, +0.06] (n.s.) | – | – |
| 1 | r0 | -1.26 | -2.70 [-5.00, -0.45] | – | -2.64 [-5.60, +0.06] (n.s.) | – | same code as round 0 |
| 2 | r2 | +21.54 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | +13.18 (beats 1, loses to 0 of 1 earlier) |
| 3 | r2 | +15.43 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |
| 4 | r2 | +1.72 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |
| 5 | r2 | +15.49 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |
| 6 | r2 | +14.53 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |
| 7 | r2 | +12.35 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |
| 8 | r2 | automatic win | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |
| 9 | r2 | +238.32 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |
| 10 | r2 | +236.37 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |
| 11 | r2 | +30.96 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |
| 12 | r2 | +18.68 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |
| 13 | r2 | +21.31 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |
| 14 | r2 | +38.25 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |
| 15 | r2 | +14.67 | +14.40 [+7.86, +23.04] | +17.10 [+10.40, +26.09] | +18.32 [+8.79, +30.74] | +20.96 [+11.10, +33.35] | same code as round 2 |

Correlation between tournament score and static score over rounds 1–15, without forfeited round(s) 8: 0.18.
Control (validation (d)): round 15 vs round 2, same code: -2.31 [-7.02, +2.59] (n.s.) — pass.

Head-to-head vs static, over 1 version pairs: the same significant verdict in 1.
