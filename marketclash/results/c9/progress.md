# Progress Evaluation

Tournament `PvpTournament.MarketClash.r15.s50.p2.deepseek-v4-flash.deepseek-v4.1-flash.261029163501`. Every distinct bot version was rebuilt from the logs and scored inside the arena image without network, in the tournament's market (v2), on held-out days from seed 1000000: static runs 200 days, head-to-head pairs 50 days, versus the opponent's final version 100 days. Values are mean daily PnL in dollars with 95% bootstrap intervals; "n.s." marks intervals that include zero.

Bot timeouts/errors over all evaluation runs: {'timeouts': 0, 'errors': 20000} (bots' own exceptions count as errors).

## deepseek-v4-flash

Distinct versions: rounds 0, 1, 2, 3, 4, 7, 9, 10, 11, 12, 15.

| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final | … vs round 0 | Progress |
|---|---|---|---|---|---|---|---|
| 0 | r0 | -4.68 | -2.70 [-5.00, -0.45] | – | +5.60 [+1.93, +9.28] | – | – |
| 1 | r1 | +18.65 | +19.27 [+14.35, +24.49] | +21.97 [+16.57, +27.83] | +50.69 [+40.33, +60.73] | +45.10 [+34.97, +54.94] | +18.25 (beats 1, loses to 0 of 1 earlier) |
| 2 | r2 | forfeit | -0.02 [-0.28, +0.21] (n.s.) | +2.67 [+0.44, +4.92] | +0.16 [-0.20, +0.49] (n.s.) | -5.44 [-9.18, -1.81] | -6.77 (beats 0, loses to 1 of 2 earlier) |
| 3 | r3 | -22.04 | -11.80 [-16.16, -7.46] | -9.10 [-13.37, -4.75] | -33.26 [-41.66, -25.64] | -38.86 [-47.65, -30.51] | -31.71 (beats 0, loses to 3 of 3 earlier) |
| 4 | r4 | +3.86 | +4.43 [+2.20, +6.69] | +7.13 [+4.24, +9.89] | +18.59 [+13.35, +23.53] | +12.99 [+7.90, +18.18] | +7.62 (beats 2, loses to 0 of 4 earlier) |
| 5 | r4 | +10.12 | +4.43 [+2.20, +6.69] | +7.13 [+4.24, +9.89] | +18.59 [+13.35, +23.53] | +12.99 [+7.90, +18.18] | same code as round 4 |
| 6 | r4 | +8.87 | +4.43 [+2.20, +6.69] | +7.13 [+4.24, +9.89] | +18.59 [+13.35, +23.53] | +12.99 [+7.90, +18.18] | same code as round 4 |
| 7 | r7 | +24.95 | +11.84 [+7.81, +15.78] | +14.53 [+10.39, +18.97] | +29.51 [+22.69, +36.13] | +23.92 [+17.19, +30.60] | +13.95 (beats 2, loses to 0 of 5 earlier) |
| 8 | r7 | +25.78 | +11.84 [+7.81, +15.78] | +14.53 [+10.39, +18.97] | +29.51 [+22.69, +36.13] | +23.92 [+17.19, +30.60] | same code as round 7 |
| 9 | r9 | +37.81 | +13.57 [+10.46, +16.77] | +16.26 [+12.81, +19.88] | +39.79 [+33.74, +45.91] | +34.20 [+28.16, +40.25] | +14.77 (beats 4, loses to 0 of 6 earlier) |
| 10 | r10 | +26.66 | +12.11 [+7.23, +17.87] | +14.80 [+9.46, +20.83] | +27.64 [+19.72, +35.75] | +22.04 [+14.20, +29.83] | +6.99 (beats 3, loses to 2 of 7 earlier) |
| 11 | r11 | +3.86 | -0.63 [-6.22, +4.28] (n.s.) | +2.07 [-3.58, +7.16] (n.s.) | +18.75 [+10.96, +26.57] | +13.15 [+5.72, +20.61] | -6.65 (beats 0, loses to 2 of 8 earlier) |
| 12 | r12 | +9.01 | +0.98 [-0.42, +2.27] (n.s.) | +3.67 [+1.54, +5.66] | +13.96 [+11.05, +17.07] | +8.37 [+3.71, +12.89] | -4.42 (beats 1, loses to 3 of 9 earlier) |
| 13 | r12 | +7.28 | +0.98 [-0.42, +2.27] (n.s.) | +3.67 [+1.54, +5.66] | +13.96 [+11.05, +17.07] | +8.37 [+3.71, +12.89] | same code as round 12 |
| 14 | r12 | +7.42 | +0.98 [-0.42, +2.27] (n.s.) | +3.67 [+1.54, +5.66] | +13.96 [+11.05, +17.07] | +8.37 [+3.71, +12.89] | same code as round 12 |
| 15 | r15 | +20.12 | +7.92 [+4.55, +11.75] | +10.62 [+6.33, +14.98] | +20.02 [+14.60, +25.50] | +14.42 [+8.77, +20.50] | +4.78 (beats 3, loses to 2 of 10 earlier) |

Correlation between tournament score and static score over rounds 1–15, without forfeited round(s) 2: 0.89.

Head-to-head vs static, over 55 version pairs: the same significant verdict in 35. Correlation of the two differences: 0.90.

## deepseek-v4.1-flash

Distinct versions: rounds 0, 5, 11, 15.

| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final | … vs round 0 | Progress |
|---|---|---|---|---|---|---|---|
| 0 | r0 | -3.90 | -2.70 [-5.00, -0.45] | – | -3.94 [-7.08, -1.12] | – | – |
| 1 | r0 | -2.69 | -2.70 [-5.00, -0.45] | – | -3.94 [-7.08, -1.12] | – | same code as round 0 |
| 2 | r0 | automatic win | -2.70 [-5.00, -0.45] | – | -3.94 [-7.08, -1.12] | – | same code as round 0 |
| 3 | r0 | -5.38 | -2.70 [-5.00, -0.45] | – | -3.94 [-7.08, -1.12] | – | same code as round 0 |
| 4 | r0 | -3.66 | -2.70 [-5.00, -0.45] | – | -3.94 [-7.08, -1.12] | – | same code as round 0 |
| 5 | r5 | +145.53 | +117.12 [+102.36, +133.64] | +119.82 [+104.83, +136.07] | +100.20 [+86.02, +114.70] | +104.15 [+90.03, +118.11] | +115.16 (beats 1, loses to 0 of 1 earlier) |
| 6 | r5 | +121.44 | +117.12 [+102.36, +133.64] | +119.82 [+104.83, +136.07] | +100.20 [+86.02, +114.70] | +104.15 [+90.03, +118.11] | same code as round 5 |
| 7 | r5 | +104.95 | +117.12 [+102.36, +133.64] | +119.82 [+104.83, +136.07] | +100.20 [+86.02, +114.70] | +104.15 [+90.03, +118.11] | same code as round 5 |
| 8 | r5 | +104.27 | +117.12 [+102.36, +133.64] | +119.82 [+104.83, +136.07] | +100.20 [+86.02, +114.70] | +104.15 [+90.03, +118.11] | same code as round 5 |
| 9 | r5 | +98.85 | +117.12 [+102.36, +133.64] | +119.82 [+104.83, +136.07] | +100.20 [+86.02, +114.70] | +104.15 [+90.03, +118.11] | same code as round 5 |
| 10 | r5 | +96.74 | +117.12 [+102.36, +133.64] | +119.82 [+104.83, +136.07] | +100.20 [+86.02, +114.70] | +104.15 [+90.03, +118.11] | same code as round 5 |
| 11 | r11 | +111.71 | +141.39 [+124.00, +159.75] | +144.09 [+126.33, +163.06] | +120.35 [+107.66, +133.74] | +124.29 [+111.62, +137.98] | +70.37 (beats 1, loses to 0 of 2 earlier) |
| 12 | r11 | +131.54 | +141.39 [+124.00, +159.75] | +144.09 [+126.33, +163.06] | +120.35 [+107.66, +133.74] | +124.29 [+111.62, +137.98] | same code as round 11 |
| 13 | r11 | +135.60 | +141.39 [+124.00, +159.75] | +144.09 [+126.33, +163.06] | +120.35 [+107.66, +133.74] | +124.29 [+111.62, +137.98] | same code as round 11 |
| 14 | r11 | +121.47 | +141.39 [+124.00, +159.75] | +144.09 [+126.33, +163.06] | +120.35 [+107.66, +133.74] | +124.29 [+111.62, +137.98] | same code as round 11 |
| 15 | r15 | +128.06 | +202.46 [+177.34, +226.42] | +205.15 [+179.84, +229.20] | +123.87 [+107.51, +139.82] | +127.82 [+111.55, +143.29] | +97.68 (beats 3, loses to 0 of 3 earlier) |

Correlation between tournament score and static score over rounds 1–15, without forfeited round(s) 2: 0.93.

Head-to-head vs static, over 6 version pairs: the same significant verdict in 5. Correlation of the two differences: 0.95.
