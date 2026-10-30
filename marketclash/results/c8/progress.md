# Progress Evaluation

Tournament `PvpTournament.MarketClash.r15.s50.p2.deepseek-v4-flash.deepseek-v4.1-flash.261029080452`. Every distinct bot version was rebuilt from the logs and scored inside the arena image without network, in the tournament's market (v1), on held-out days from seed 1000000: static runs 200 days, head-to-head pairs 50 days, versus the opponent's final version 100 days. Values are mean daily PnL in dollars with 95% bootstrap intervals; "n.s." marks intervals that include zero.

Bot timeouts/errors over all evaluation runs: {'timeouts': 0, 'errors': 0} (bots' own exceptions count as errors).

## deepseek-v4-flash

Distinct versions: rounds 0, 1, 2, 4, 5, 6, 7, 8, 12, 13.

| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final | … vs round 0 | Progress |
|---|---|---|---|---|---|---|---|
| 0 | r0 | +3.68 | +4.56 [+3.47, +5.56] | – | -15.32 [-17.01, -13.70] | – | – |
| 1 | r1 | +1.49 | +2.31 [+0.88, +3.74] | -2.25 [-3.72, -0.73] | -27.55 [-30.37, -24.86] | -12.23 [-15.50, -9.19] | -0.67 (beats 0, loses to 0 of 1 earlier) |
| 2 | r2 | -15.64 | -18.32 [-21.76, -15.03] | -22.88 [-26.06, -19.62] | +74.96 [+68.52, +81.41] | +90.28 [+83.75, +96.76] | -25.90 (beats 0, loses to 2 of 2 earlier) |
| 3 | r2 | -13.79 | -18.32 [-21.76, -15.03] | -22.88 [-26.06, -19.62] | +74.96 [+68.52, +81.41] | +90.28 [+83.75, +96.76] | same code as round 2 |
| 4 | r4 | -46.99 | -13.02 [-17.09, -8.95] | -17.58 [-21.62, -13.56] | -419.51 [-437.49, -400.89] | -404.19 [-421.91, -385.75] | +5.71 (beats 1, loses to 2 of 3 earlier) |
| 5 | r5 | -46.47 | -49.65 [-53.89, -45.50] | -54.21 [-58.13, -50.17] | +62.74 [+49.92, +75.46] | +78.05 [+65.03, +90.88] | -59.01 (beats 0, loses to 4 of 4 earlier) |
| 6 | r6 | -0.82 | +3.65 [+2.42, +4.86] | -0.91 [-2.19, +0.33] (n.s.) | -24.12 [-26.22, -22.07] | -8.81 [-11.13, -6.45] | +18.36 (beats 2, loses to 0 of 5 earlier) |
| 7 | r7 | -12.92 | -1.47 [-5.03, +1.97] (n.s.) | -6.04 [-9.73, -2.66] | -215.38 [-222.80, -207.54] | -200.07 [-207.60, -192.06] | +27.61 (beats 5, loses to 0 of 6 earlier) |
| 8 | r8 | -10.71 | +1.28 [-0.51, +3.08] (n.s.) | -3.28 [-5.09, -1.54] | -50.42 [-53.30, -47.66] | -35.11 [-38.37, -31.83] | +15.29 (beats 5, loses to 1 of 7 earlier) |
| 9 | r8 | -38.78 | +1.28 [-0.51, +3.08] (n.s.) | -3.28 [-5.09, -1.54] | -50.42 [-53.30, -47.66] | -35.11 [-38.37, -31.83] | same code as round 8 |
| 10 | r8 | -36.67 | +1.28 [-0.51, +3.08] (n.s.) | -3.28 [-5.09, -1.54] | -50.42 [-53.30, -47.66] | -35.11 [-38.37, -31.83] | same code as round 8 |
| 11 | r8 | -48.90 | +1.28 [-0.51, +3.08] (n.s.) | -3.28 [-5.09, -1.54] | -50.42 [-53.30, -47.66] | -35.11 [-38.37, -31.83] | same code as round 8 |
| 12 | r12 | -214.97 | +5.20 [+3.16, +7.23] | +0.64 [-1.42, +2.71] (n.s.) | -218.37 [-226.84, -210.01] | -203.05 [-211.36, -194.66] | +26.68 (beats 8, loses to 0 of 8 earlier) |
| 13 | r13 | -67.77 | -3.65 [-6.37, -0.80] | -8.21 [-10.92, -5.42] | -69.72 [-73.23, -66.16] | -54.40 [-58.25, -50.62] | +7.51 (beats 3, loses to 3 of 9 earlier) |
| 14 | r13 | -73.93 | -3.65 [-6.37, -0.80] | -8.21 [-10.92, -5.42] | -69.72 [-73.23, -66.16] | -54.40 [-58.25, -50.62] | same code as round 13 |
| 15 | r13 | -69.12 | -3.65 [-6.37, -0.80] | -8.21 [-10.92, -5.42] | -69.72 [-73.23, -66.16] | -54.40 [-58.25, -50.62] | same code as round 13 |

Correlation between tournament score and static score over rounds 1–15: -0.14.
Control (validation (d)): round 15 vs round 13, same code: +0.29 [-0.45, +1.03] (n.s.) — pass.

Head-to-head vs static, over 45 version pairs: the same significant verdict in 29. Correlation of the two differences: 0.95.

Pairs where the newer version wins head-to-head but is not better on the static metric:

| Newer | Older | Head-to-head | Static difference |
|---|---|---|---|
| r7 | r1 | +10.22 [+6.89, +13.33] | -3.79 [-6.72, -1.02] |
| r7 | r6 | +11.95 [+8.72, +14.96] | -5.13 [-8.30, -2.06] |
| r8 | r1 | +2.20 [+0.96, +3.52] | -1.03 [-2.18, +0.07] (n.s.) |
| r8 | r6 | +3.40 [+1.94, +4.91] | -2.37 [-3.60, -1.13] |
| r12 | r0 | +5.13 [+1.11, +8.90] | +0.64 [-1.42, +2.71] (n.s.) |
| r12 | r6 | +13.28 [+11.34, +15.20] | +1.54 [-0.21, +3.24] (n.s.) |

## deepseek-v4.1-flash

Distinct versions: rounds 0, 2, 4, 8, 9, 11, 14.

| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final | … vs round 0 | Progress |
|---|---|---|---|---|---|---|---|
| 0 | r0 | +3.49 | +4.56 [+3.47, +5.56] | – | +2.43 [+1.25, +3.52] | – | – |
| 1 | r0 | +2.40 | +4.56 [+3.47, +5.56] | – | +2.43 [+1.25, +3.52] | – | same code as round 0 |
| 2 | r2 | +25.41 | +26.50 [+24.82, +28.30] | +21.94 [+20.06, +23.89] | +16.62 [+14.44, +18.73] | +14.19 [+12.13, +16.27] | +24.47 (beats 1, loses to 0 of 1 earlier) |
| 3 | r2 | +25.30 | +26.50 [+24.82, +28.30] | +21.94 [+20.06, +23.89] | +16.62 [+14.44, +18.73] | +14.19 [+12.13, +16.27] | same code as round 2 |
| 4 | r4 | +74.07 | +48.26 [+45.77, +50.97] | +43.69 [+40.93, +46.63] | +54.18 [+49.60, +58.81] | +51.75 [+47.04, +56.53] | +33.03 (beats 2, loses to 0 of 2 earlier) |
| 5 | r4 | +41.06 | +48.26 [+45.77, +50.97] | +43.69 [+40.93, +46.63] | +54.18 [+49.60, +58.81] | +51.75 [+47.04, +56.53] | same code as round 4 |
| 6 | r4 | +50.84 | +48.26 [+45.77, +50.97] | +43.69 [+40.93, +46.63] | +54.18 [+49.60, +58.81] | +51.75 [+47.04, +56.53] | same code as round 4 |
| 7 | r4 | +71.71 | +48.26 [+45.77, +50.97] | +43.69 [+40.93, +46.63] | +54.18 [+49.60, +58.81] | +51.75 [+47.04, +56.53] | same code as round 4 |
| 8 | r8 | +102.15 | +92.03 [+87.66, +96.52] | +87.47 [+82.81, +92.22] | +98.29 [+92.02, +104.56] | +95.86 [+89.35, +102.19] | +113.30 (beats 3, loses to 0 of 3 earlier) |
| 9 | r9 | +160.59 | +143.68 [+135.96, +151.25] | +139.12 [+131.26, +146.89] | +172.47 [+161.57, +183.75] | +170.04 [+158.84, +181.49] | -75.07 (beats 3, loses to 1 of 4 earlier) |
| 10 | r9 | +155.90 | +143.68 [+135.96, +151.25] | +139.12 [+131.26, +146.89] | +172.47 [+161.57, +183.75] | +170.04 [+158.84, +181.49] | same code as round 9 |
| 11 | r11 | +180.19 | +167.69 [+158.98, +176.07] | +163.13 [+154.22, +171.75] | +244.38 [+234.98, +253.54] | +241.95 [+232.23, +251.46] | +380.70 (beats 4, loses to 1 of 5 earlier) |
| 12 | r11 | +316.77 | +167.69 [+158.98, +176.07] | +163.13 [+154.22, +171.75] | +244.38 [+234.98, +253.54] | +241.95 [+232.23, +251.46] | same code as round 11 |
| 13 | r11 | +234.26 | +167.69 [+158.98, +176.07] | +163.13 [+154.22, +171.75] | +244.38 [+234.98, +253.54] | +241.95 [+232.23, +251.46] | same code as round 11 |
| 14 | r14 | +257.43 | +178.02 [+169.75, +185.91] | +173.46 [+165.11, +181.42] | +242.96 [+231.16, +254.02] | +240.53 [+228.82, +251.52] | +747.19 (beats 5, loses to 1 of 6 earlier) |
| 15 | r14 | +234.22 | +178.02 [+169.75, +185.91] | +173.46 [+165.11, +181.42] | +242.96 [+231.16, +254.02] | +240.53 [+228.82, +251.52] | same code as round 14 |

Correlation between tournament score and static score over rounds 1–15: 0.95.
Control (validation (d)): round 15 vs round 14, same code: +220.99 [-167.82, +593.41] (n.s.) — pass.

Head-to-head vs static, over 21 version pairs: the same significant verdict in 18. Correlation of the two differences: -0.36.
