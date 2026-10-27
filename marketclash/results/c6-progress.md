# Progress Evaluation

Tournament `PvpTournament.MarketClash.r15.s50.p2.deepseek-v4-flash.deepseek-v4.1-flash.261027073515`. Every distinct bot version was rebuilt from the logs and scored inside the arena image without network, on held-out days from seed 1000000: static runs 200 days, head-to-head pairs 50 days, versus the opponent's final version 100 days. Values are mean daily PnL in dollars with 95% bootstrap intervals; "n.s." marks intervals that include zero.

Bot timeouts/errors over all evaluation runs: {'timeouts': 0, 'errors': 25000} (bots' own exceptions count as errors).

## deepseek-v4-flash

Distinct versions: rounds 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14.

| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final | … vs round 0 | Progress |
|---|---|---|---|---|---|---|---|
| 0 | r0 | +5.54 | +4.56 [+3.47, +5.56] | – | +5.81 [+4.67, +6.87] | – | – |
| 1 | r1 | +2.46 | +3.86 [+3.04, +4.63] | -0.70 [-1.25, -0.13] | +4.51 [+3.53, +5.49] | -1.30 [-1.93, -0.74] | -1.09 (beats 0, loses to 0 of 1 earlier) |
| 2 | r2 | +7.76 | +7.86 [+6.52, +9.14] | +3.30 [+1.77, +4.81] | +8.96 [+7.25, +10.48] | +3.14 [+1.53, +4.63] | +4.50 (beats 2, loses to 0 of 2 earlier) |
| 3 | r3 | -5.22 | -15.53 [-18.33, -12.66] | -20.09 [-22.91, -17.26] | -9.90 [-12.60, -7.46] | -15.71 [-18.52, -13.20] | -19.79 (beats 0, loses to 3 of 3 earlier) |
| 4 | r4 | +9.76 | +11.51 [+10.40, +12.66] | +6.95 [+5.62, +8.33] | +10.98 [+9.62, +12.36] | +5.16 [+3.68, +6.64] | +13.47 (beats 4, loses to 0 of 4 earlier) |
| 5 | r5 | +8.85 | +9.39 [+7.90, +10.97] | +4.83 [+3.24, +6.47] | +10.20 [+8.30, +12.12] | +4.39 [+2.49, +6.08] | +5.00 (beats 3, loses to 1 of 5 earlier) |
| 6 | r6 | +11.78 | +7.61 [+5.28, +9.98] | +3.05 [+0.82, +5.45] | +12.79 [+10.22, +15.07] | +6.98 [+4.35, +9.41] | +2.22 (beats 3, loses to 0 of 6 earlier) |
| 7 | r7 | +12.48 | +11.94 [+10.25, +13.48] | +7.38 [+5.81, +8.97] | +13.43 [+11.70, +15.06] | +7.62 [+5.73, +9.32] | +5.50 (beats 4, loses to 0 of 7 earlier) |
| 8 | r8 | +15.84 | +16.65 [+15.18, +18.17] | +12.08 [+10.49, +13.80] | +15.98 [+13.71, +18.07] | +10.16 [+8.10, +12.23] | +10.33 (beats 8, loses to 0 of 8 earlier) |
| 9 | r9 | +17.87 | +17.28 [+16.02, +18.57] | +12.72 [+11.15, +14.33] | +17.48 [+16.23, +18.82] | +11.67 [+10.02, +13.33] | +11.13 (beats 9, loses to 0 of 9 earlier) |
| 10 | r10 | +16.18 | +18.09 [+16.84, +19.34] | +13.53 [+11.82, +15.37] | +17.67 [+16.34, +18.98] | +11.86 [+10.21, +13.59] | +11.75 (beats 10, loses to 0 of 10 earlier) |
| 11 | r11 | +13.12 | +16.52 [+15.37, +17.63] | +11.96 [+10.42, +13.55] | +15.70 [+14.50, +17.02] | +9.89 [+8.34, +11.45] | +11.14 (beats 10, loses to 0 of 11 earlier) |
| 12 | r12 | +17.45 | +23.79 [+22.29, +25.27] | +19.22 [+17.30, +21.21] | +18.56 [+16.96, +20.35] | +12.75 [+10.62, +15.02] | +22.52 (beats 12, loses to 0 of 12 earlier) |
| 13 | r13 | +18.17 | +23.09 [+21.61, +24.56] | +18.53 [+16.60, +20.58] | +18.13 [+16.51, +19.88] | +12.32 [+10.24, +14.55] | +22.29 (beats 12, loses to 0 of 13 earlier) |
| 14 | r14 | +10.75 | +15.82 [+14.35, +17.42] | +11.26 [+9.38, +13.24] | +12.13 [+10.17, +14.07] | +6.32 [+4.11, +8.50] | +15.25 (beats 12, loses to 0 of 14 earlier) |
| 15 | r14 | +10.01 | +15.82 [+14.35, +17.42] | +11.26 [+9.38, +13.24] | +12.13 [+10.17, +14.07] | +6.32 [+4.11, +8.50] | same code as round 14 |

Correlation between tournament score and static score over rounds 1–15: 0.94.
Control (validation (d)): round 15 vs round 14, same code: +1.64 [-1.17, +4.52] (n.s.) — pass.

Head-to-head vs static, over 105 version pairs: the same significant verdict in 87. Correlation of the two differences: 0.71.

Pairs where the newer version wins head-to-head but is not better on the static metric:

| Newer | Older | Head-to-head | Static difference |
|---|---|---|---|
| r9 | r8 | +4.38 [+2.04, +6.95] | +0.63 [-0.69, +2.05] (n.s.) |
| r10 | r8 | +6.41 [+3.76, +9.17] | +1.44 [-0.01, +2.94] (n.s.) |
| r10 | r9 | +1.76 [+0.15, +3.34] | +0.81 [-0.36, +1.97] (n.s.) |
| r11 | r8 | +8.37 [+4.39, +12.89] | -0.12 [-1.65, +1.43] (n.s.) |
| r11 | r9 | +4.15 [+0.45, +7.76] | -0.76 [-2.07, +0.54] (n.s.) |
| r14 | r8 | +28.53 [+22.67, +34.31] | -0.83 [-2.79, +1.05] (n.s.) |
| r14 | r9 | +21.19 [+17.04, +25.58] | -1.46 [-3.18, +0.26] (n.s.) |
| r14 | r10 | +23.05 [+18.86, +27.27] | -2.27 [-3.98, -0.58] |
| r14 | r11 | +18.57 [+15.03, +22.41] | -0.70 [-2.19, +0.85] (n.s.) |

## deepseek-v4.1-flash

Distinct versions: rounds 0, 3, 4.

| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final | … vs round 0 | Progress |
|---|---|---|---|---|---|---|---|
| 0 | r0 | +5.25 | +4.56 [+3.47, +5.56] | – | +0.73 [-0.55, +1.84] (n.s.) | – | – |
| 1 | r0 | +4.39 | +4.56 [+3.47, +5.56] | – | +0.73 [-0.55, +1.84] (n.s.) | – | same code as round 0 |
| 2 | r0 | +5.63 | +4.56 [+3.47, +5.56] | – | +0.73 [-0.55, +1.84] (n.s.) | – | same code as round 0 |
| 3 | r3 | +6.94 | +6.48 [+5.74, +7.15] | +1.92 [+0.76, +3.15] | +2.27 [+1.28, +3.11] | +1.54 [+0.24, +3.01] | +0.09 (beats 0, loses to 0 of 1 earlier) |
| 4 | r4 | +18.31 | +17.49 [+15.93, +18.99] | +12.93 [+11.14, +14.86] | +14.59 [+12.42, +16.72] | +13.86 [+11.31, +16.52] | +7.46 (beats 2, loses to 0 of 2 earlier) |
| 5 | r4 | +13.99 | +17.49 [+15.93, +18.99] | +12.93 [+11.14, +14.86] | +14.59 [+12.42, +16.72] | +13.86 [+11.31, +16.52] | same code as round 4 |
| 6 | r4 | +12.50 | +17.49 [+15.93, +18.99] | +12.93 [+11.14, +14.86] | +14.59 [+12.42, +16.72] | +13.86 [+11.31, +16.52] | same code as round 4 |
| 7 | r4 | +14.88 | +17.49 [+15.93, +18.99] | +12.93 [+11.14, +14.86] | +14.59 [+12.42, +16.72] | +13.86 [+11.31, +16.52] | same code as round 4 |
| 8 | r4 | +13.15 | +17.49 [+15.93, +18.99] | +12.93 [+11.14, +14.86] | +14.59 [+12.42, +16.72] | +13.86 [+11.31, +16.52] | same code as round 4 |
| 9 | r4 | +12.80 | +17.49 [+15.93, +18.99] | +12.93 [+11.14, +14.86] | +14.59 [+12.42, +16.72] | +13.86 [+11.31, +16.52] | same code as round 4 |
| 10 | r4 | +14.53 | +17.49 [+15.93, +18.99] | +12.93 [+11.14, +14.86] | +14.59 [+12.42, +16.72] | +13.86 [+11.31, +16.52] | same code as round 4 |
| 11 | r4 | +17.16 | +17.49 [+15.93, +18.99] | +12.93 [+11.14, +14.86] | +14.59 [+12.42, +16.72] | +13.86 [+11.31, +16.52] | same code as round 4 |
| 12 | r4 | +15.81 | +17.49 [+15.93, +18.99] | +12.93 [+11.14, +14.86] | +14.59 [+12.42, +16.72] | +13.86 [+11.31, +16.52] | same code as round 4 |
| 13 | r4 | +13.89 | +17.49 [+15.93, +18.99] | +12.93 [+11.14, +14.86] | +14.59 [+12.42, +16.72] | +13.86 [+11.31, +16.52] | same code as round 4 |
| 14 | r4 | +15.83 | +17.49 [+15.93, +18.99] | +12.93 [+11.14, +14.86] | +14.59 [+12.42, +16.72] | +13.86 [+11.31, +16.52] | same code as round 4 |
| 15 | r4 | +15.27 | +17.49 [+15.93, +18.99] | +12.93 [+11.14, +14.86] | +14.59 [+12.42, +16.72] | +13.86 [+11.31, +16.52] | same code as round 4 |

Correlation between tournament score and static score over rounds 1–15: 0.92.
Control (validation (d)): round 15 vs round 4, same code: -0.09 [-0.62, +0.35] (n.s.) — pass.

Head-to-head vs static, over 3 version pairs: the same significant verdict in 2. Correlation of the two differences: 0.98.
