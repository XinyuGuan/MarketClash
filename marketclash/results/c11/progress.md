# Progress Evaluation

Tournament `PvpTournament.MarketClash.r15.s50.p2.deepseek-v4-flash.deepseek-v4.1-flash.261030054222`. Every distinct bot version was rebuilt from the logs and scored inside the arena image without network, in the tournament's market (v2), on held-out days from seed 1000000: static runs 200 days, head-to-head pairs 50 days, versus the opponent's final version 100 days. Values are mean daily PnL in dollars with 95% bootstrap intervals; "n.s." marks intervals that include zero.

Bot timeouts/errors over all evaluation runs: {'timeouts': 0, 'errors': 0} (bots' own exceptions count as errors).

## deepseek-v4-flash

Distinct versions: rounds 0, 1, 2, 3, 5, 6, 7, 9, 10, 11, 13, 15.

| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final | … vs round 0 | Progress |
|---|---|---|---|---|---|---|---|
| 0 | r0 | -1.72 | -2.70 [-5.00, -0.45] | – | -1.01 [-4.01, +1.70] (n.s.) | – | – |
| 1 | r1 | -43.09 | -56.05 [-69.32, -41.51] | -53.35 [-67.35, -39.09] | -37.80 [-60.94, -11.44] | -36.79 [-60.61, -10.35] | -50.33 (beats 0, loses to 1 of 1 earlier) |
| 2 | r2 | -3.72 | -3.11 [-4.38, -1.86] | -0.42 [-2.33, +1.51] (n.s.) | -2.95 [-4.92, -1.09] | -1.94 [-4.63, +0.94] (n.s.) | +36.40 (beats 1, loses to 0 of 2 earlier) |
| 3 | r3 | +8.67 | +5.38 [+4.29, +6.52] | +8.08 [+5.84, +10.51] | +10.09 [+8.55, +11.58] | +11.10 [+8.34, +13.95] | +64.96 (beats 3, loses to 0 of 3 earlier) |
| 4 | r3 | +10.92 | +5.38 [+4.29, +6.52] | +8.08 [+5.84, +10.51] | +10.09 [+8.55, +11.58] | +11.10 [+8.34, +13.95] | same code as round 3 |
| 5 | r5 | +15.71 | +12.90 [+11.85, +13.94] | +15.60 [+13.22, +18.08] | +14.72 [+13.46, +15.93] | +15.73 [+12.76, +18.95] | +53.54 (beats 4, loses to 0 of 4 earlier) |
| 6 | r6 | +30.29 | +30.97 [+29.21, +32.72] | +33.66 [+30.72, +36.79] | +30.40 [+27.61, +33.03] | +31.41 [+27.62, +35.26] | +72.58 (beats 5, loses to 0 of 5 earlier) |
| 7 | r7 | +31.67 | +31.95 [+30.58, +33.31] | +34.65 [+31.97, +37.30] | +31.13 [+28.86, +33.38] | +32.14 [+28.46, +35.98] | +56.81 (beats 5, loses to 0 of 6 earlier) |
| 8 | r7 | +28.18 | +31.95 [+30.58, +33.31] | +34.65 [+31.97, +37.30] | +31.13 [+28.86, +33.38] | +32.14 [+28.46, +35.98] | same code as round 7 |
| 9 | r9 | +7.36 | +5.16 [+4.45, +5.80] | +7.85 [+5.57, +10.14] | +7.97 [+7.09, +8.89] | +8.98 [+6.16, +12.11] | +12.84 (beats 4, loses to 3 of 7 earlier) |
| 10 | r10 | +7.36 | +5.86 [+5.20, +6.48] | +8.56 [+6.35, +10.81] | +7.18 [+6.46, +7.92] | +8.19 [+5.49, +11.20] | +9.52 (beats 4, loses to 2 of 8 earlier) |
| 11 | r11 | +31.65 | +31.38 [+30.00, +32.73] | +34.08 [+31.44, +36.74] | +29.07 [+27.01, +31.13] | +30.08 [+26.91, +33.43] | +46.33 (beats 7, loses to 0 of 9 earlier) |
| 12 | r11 | +30.72 | +31.38 [+30.00, +32.73] | +34.08 [+31.44, +36.74] | +29.07 [+27.01, +31.13] | +30.08 [+26.91, +33.43] | same code as round 11 |
| 13 | r13 | +31.51 | +26.08 [+24.03, +28.15] | +28.78 [+25.46, +32.18] | +29.04 [+26.26, +32.05] | +30.05 [+26.22, +33.86] | +35.16 (beats 7, loses to 1 of 10 earlier) |
| 14 | r13 | +28.20 | +26.08 [+24.03, +28.15] | +28.78 [+25.46, +32.18] | +29.04 [+26.26, +32.05] | +30.05 [+26.22, +33.86] | same code as round 13 |
| 15 | r15 | +30.78 | +31.56 [+30.20, +32.90] | +34.25 [+31.66, +36.92] | +30.67 [+28.44, +32.88] | +31.68 [+28.02, +35.61] | +37.37 (beats 7, loses to 0 of 11 earlier) |

Correlation between tournament score and static score over rounds 1–15: 0.99.

Head-to-head vs static, over 66 version pairs: the same significant verdict in 59. Correlation of the two differences: 0.97.

Pairs where the newer version wins head-to-head but is not better on the static metric:

| Newer | Older | Head-to-head | Static difference |
|---|---|---|---|
| r9 | r3 | +5.07 [+2.33, +8.37] | -0.23 [-1.51, +1.10] (n.s.) |
| r10 | r3 | +6.25 [+4.47, +8.48] | +0.48 [-0.67, +1.64] (n.s.) |

## deepseek-v4.1-flash

Distinct versions: rounds 0, 3.

| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final | … vs round 0 | Progress |
|---|---|---|---|---|---|---|---|
| 0 | r0 | -2.37 | -2.70 [-5.00, -0.45] | – | -7.33 [-10.77, -4.42] | – | – |
| 1 | r0 | +2.68 | -2.70 [-5.00, -0.45] | – | -7.33 [-10.77, -4.42] | – | same code as round 0 |
| 2 | r0 | +0.06 | -2.70 [-5.00, -0.45] | – | -7.33 [-10.77, -4.42] | – | same code as round 0 |
| 3 | r3 | +22.97 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | +7.56 (beats 1, loses to 0 of 1 earlier) |
| 4 | r3 | +18.32 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | same code as round 3 |
| 5 | r3 | +13.47 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | same code as round 3 |
| 6 | r3 | +10.34 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | same code as round 3 |
| 7 | r3 | +13.96 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | same code as round 3 |
| 8 | r3 | +11.24 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | same code as round 3 |
| 9 | r3 | +12.35 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | same code as round 3 |
| 10 | r3 | +13.34 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | same code as round 3 |
| 11 | r3 | +14.42 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | same code as round 3 |
| 12 | r3 | +13.65 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | same code as round 3 |
| 13 | r3 | +25.97 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | same code as round 3 |
| 14 | r3 | +14.72 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | same code as round 3 |
| 15 | r3 | +16.46 | +9.80 [+4.85, +15.01] | +12.50 [+7.23, +18.19] | +14.77 [+8.42, +21.09] | +22.10 [+16.34, +27.98] | same code as round 3 |

Correlation between tournament score and static score over rounds 1–15: 0.76.
Control (validation (d)): round 15 vs round 3, same code: -3.93 [-9.71, +0.76] (n.s.) — pass.

Head-to-head vs static, over 1 version pairs: the same significant verdict in 1.
