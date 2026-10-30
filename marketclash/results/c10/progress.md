# Progress Evaluation

Tournament `PvpTournament.MarketClash.r15.s50.p2.deepseek-v4-flash.deepseek-v4.1-flash.261029233726`. Every distinct bot version was rebuilt from the logs and scored inside the arena image without network, in the tournament's market (v1), on held-out days from seed 1000000: static runs 200 days, head-to-head pairs 50 days, versus the opponent's final version 100 days. Values are mean daily PnL in dollars with 95% bootstrap intervals; "n.s." marks intervals that include zero.

Bot timeouts/errors over all evaluation runs: {'timeouts': 0, 'errors': 0} (bots' own exceptions count as errors).

## deepseek-v4-flash

Distinct versions: rounds 0, 1, 2, 4, 8, 11.

| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final | … vs round 0 | Progress |
|---|---|---|---|---|---|---|---|
| 0 | r0 | +5.04 | +4.56 [+3.47, +5.56] | – | +3.02 [+1.94, +4.06] | – | – |
| 1 | r1 | +0.70 | +6.59 [+4.91, +8.11] | +2.03 [+0.49, +3.51] | +2.15 [+0.34, +3.94] | -0.87 [-2.39, +0.57] (n.s.) | +1.91 (beats 0, loses to 0 of 1 earlier) |
| 2 | r2 | -3.49 | -4.07 [-5.21, -2.93] | -8.63 [-9.97, -7.27] | -3.58 [-4.76, -2.45] | -6.60 [-8.11, -5.17] | -10.98 (beats 0, loses to 2 of 2 earlier) |
| 3 | r2 | -4.76 | -4.07 [-5.21, -2.93] | -8.63 [-9.97, -7.27] | -3.58 [-4.76, -2.45] | -6.60 [-8.11, -5.17] | same code as round 2 |
| 4 | r4 | -1.85 | -0.55 [-1.25, +0.13] (n.s.) | -5.11 [-6.18, -4.02] | -1.98 [-2.72, -1.31] | -5.00 [-6.09, -3.93] | -4.66 (beats 1, loses to 2 of 3 earlier) |
| 5 | r4 | -2.29 | -0.55 [-1.25, +0.13] (n.s.) | -5.11 [-6.18, -4.02] | -1.98 [-2.72, -1.31] | -5.00 [-6.09, -3.93] | same code as round 4 |
| 6 | r4 | -1.92 | -0.55 [-1.25, +0.13] (n.s.) | -5.11 [-6.18, -4.02] | -1.98 [-2.72, -1.31] | -5.00 [-6.09, -3.93] | same code as round 4 |
| 7 | r4 | -2.82 | -0.55 [-1.25, +0.13] (n.s.) | -5.11 [-6.18, -4.02] | -1.98 [-2.72, -1.31] | -5.00 [-6.09, -3.93] | same code as round 4 |
| 8 | r8 | -8.94 | -11.27 [-14.58, -7.96] | -15.84 [-19.12, -12.64] | -6.80 [-9.76, -3.88] | -9.82 [-12.59, -7.08] | -13.88 (beats 0, loses to 4 of 4 earlier) |
| 9 | r8 | -11.47 | -11.27 [-14.58, -7.96] | -15.84 [-19.12, -12.64] | -6.80 [-9.76, -3.88] | -9.82 [-12.59, -7.08] | same code as round 8 |
| 10 | r8 | -9.30 | -11.27 [-14.58, -7.96] | -15.84 [-19.12, -12.64] | -6.80 [-9.76, -3.88] | -9.82 [-12.59, -7.08] | same code as round 8 |
| 11 | r11 | +14.18 | +10.34 [+9.19, +11.50] | +5.77 [+4.39, +7.25] | +15.73 [+14.38, +17.07] | +12.71 [+11.23, +14.18] | +17.23 (beats 5, loses to 0 of 5 earlier) |
| 12 | r11 | +16.94 | +10.34 [+9.19, +11.50] | +5.77 [+4.39, +7.25] | +15.73 [+14.38, +17.07] | +12.71 [+11.23, +14.18] | same code as round 11 |
| 13 | r11 | +15.09 | +10.34 [+9.19, +11.50] | +5.77 [+4.39, +7.25] | +15.73 [+14.38, +17.07] | +12.71 [+11.23, +14.18] | same code as round 11 |
| 14 | r11 | +15.98 | +10.34 [+9.19, +11.50] | +5.77 [+4.39, +7.25] | +15.73 [+14.38, +17.07] | +12.71 [+11.23, +14.18] | same code as round 11 |
| 15 | r11 | +13.10 | +10.34 [+9.19, +11.50] | +5.77 [+4.39, +7.25] | +15.73 [+14.38, +17.07] | +12.71 [+11.23, +14.18] | same code as round 11 |

Correlation between tournament score and static score over rounds 1–15: 0.95.
Control (validation (d)): round 15 vs round 11, same code: -0.41 [-0.96, +0.15] (n.s.) — pass.

Head-to-head vs static, over 15 version pairs: the same significant verdict in 14. Correlation of the two differences: 0.98.

## deepseek-v4.1-flash

Distinct versions: rounds 0, 7.

| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final | … vs round 0 | Progress |
|---|---|---|---|---|---|---|---|
| 0 | r0 | +5.02 | +4.56 [+3.47, +5.56] | – | +0.49 [-0.45, +1.41] (n.s.) | – | – |
| 1 | r0 | +1.04 | +4.56 [+3.47, +5.56] | – | +0.49 [-0.45, +1.41] (n.s.) | – | same code as round 0 |
| 2 | r0 | +6.31 | +4.56 [+3.47, +5.56] | – | +0.49 [-0.45, +1.41] (n.s.) | – | same code as round 0 |
| 3 | r0 | +4.19 | +4.56 [+3.47, +5.56] | – | +0.49 [-0.45, +1.41] (n.s.) | – | same code as round 0 |
| 4 | r0 | +4.72 | +4.56 [+3.47, +5.56] | – | +0.49 [-0.45, +1.41] (n.s.) | – | same code as round 0 |
| 5 | r0 | +2.24 | +4.56 [+3.47, +5.56] | – | +0.49 [-0.45, +1.41] (n.s.) | – | same code as round 0 |
| 6 | r0 | +5.17 | +4.56 [+3.47, +5.56] | – | +0.49 [-0.45, +1.41] (n.s.) | – | same code as round 0 |
| 7 | r7 | +22.83 | +26.65 [+24.91, +28.30] | +22.08 [+20.26, +23.97] | +6.93 [+4.97, +8.85] | +6.44 [+4.47, +8.44] | +22.20 (beats 1, loses to 0 of 1 earlier) |
| 8 | r7 | +27.65 | +26.65 [+24.91, +28.30] | +22.08 [+20.26, +23.97] | +6.93 [+4.97, +8.85] | +6.44 [+4.47, +8.44] | same code as round 7 |
| 9 | r7 | +25.73 | +26.65 [+24.91, +28.30] | +22.08 [+20.26, +23.97] | +6.93 [+4.97, +8.85] | +6.44 [+4.47, +8.44] | same code as round 7 |
| 10 | r7 | +25.03 | +26.65 [+24.91, +28.30] | +22.08 [+20.26, +23.97] | +6.93 [+4.97, +8.85] | +6.44 [+4.47, +8.44] | same code as round 7 |
| 11 | r7 | +8.58 | +26.65 [+24.91, +28.30] | +22.08 [+20.26, +23.97] | +6.93 [+4.97, +8.85] | +6.44 [+4.47, +8.44] | same code as round 7 |
| 12 | r7 | +8.60 | +26.65 [+24.91, +28.30] | +22.08 [+20.26, +23.97] | +6.93 [+4.97, +8.85] | +6.44 [+4.47, +8.44] | same code as round 7 |
| 13 | r7 | +7.92 | +26.65 [+24.91, +28.30] | +22.08 [+20.26, +23.97] | +6.93 [+4.97, +8.85] | +6.44 [+4.47, +8.44] | same code as round 7 |
| 14 | r7 | +5.79 | +26.65 [+24.91, +28.30] | +22.08 [+20.26, +23.97] | +6.93 [+4.97, +8.85] | +6.44 [+4.47, +8.44] | same code as round 7 |
| 15 | r7 | +6.41 | +26.65 [+24.91, +28.30] | +22.08 [+20.26, +23.97] | +6.93 [+4.97, +8.85] | +6.44 [+4.47, +8.44] | same code as round 7 |

Correlation between tournament score and static score over rounds 1–15: 0.62.
Control (validation (d)): round 15 vs round 7, same code: +0.42 [-0.41, +1.25] (n.s.) — pass.

Head-to-head vs static, over 1 version pairs: the same significant verdict in 1.
