# H_v1: A Held-Out Family Around v1

In H, each v1 tournament has a final version far worse than the starter, and no v2 tournament does
([`repeats.md`](repeats.md)). H keeps v2's mechanisms, so this may come from H's distance from v1.
H_v1 tests that (DEVLOG 051): the same 36 draws as H, with v1's mechanisms in place of v2's, i.e. a
reverting fundamental (κ = 0.005) and market makers that quote around the mid. The design and its
reading were fixed before the first run. This is an exploratory analysis; H remains the protocol's
held-out family.

## Runs

- Generated from `0e0ab5a`, 2026-10-30 14:49–15:58 PDT. 26 of 36 candidates were accepted (DEVLOG
  052, `markets/heldout-v1/`).
- Each of H's 13 configurations has its counterpart in H_v1 ("matched": candidates 09, 10, 11, 12,
  14, 18, 19, 20, 22, 27, 28, 30, 35). Matched pairs share every drawn parameter and differ only in
  the mechanisms. The other 13 configurations of H_v1 ("unmatched") have no counterpart in H.
- Static scores of every distinct version of C6–C11 in each configuration, 100 days each, on the
  evaluation days of H. Scored 2026-10-30 15:58 to 2026-10-31 01:01, no model cost. There are no
  panel scores in H_v1.
- Raw values in [`heldout-v1/`](heldout-v1/): per tournament the output of `rankings.py`
  (`cN-rankings.json`) and of `outcomes.py --held-out held-out-v1` (`cN-outcomes.json`), and the
  comparison of `tools/compare_heldout.py` (`compare.json`).

## Held-out progress of the final versions

Δ_held of each final version, in $ per day against the starter, with 95% intervals in
`compare.json`. "Better / worse" counts the configurations where the final version is significantly
better or worse than the starter.

| Run | Final version | Δ_train | Δ_held, H | Δ_held, H_v1 | H_v1 matched | H_v1 unmatched | Better / worse, H | Better / worse, H_v1 |
|---|---|---|---|---|---|---|---|---|
| C6 (v1) | V4 Flash r14 | +11.32 | **−57.22** | +0.29 (n.s.) | −1.44 | +2.02 | 1 / 11 | 12 / 10 |
| C6 (v1) | V4.1 Flash r4 | +12.50 | +21.54 | +15.80 | +11.65 | +19.95 | 7 / 5 | 26 / 0 |
| C8 (v1) | V4 Flash r13 | −7.70 | −5.94 | −11.42 | +0.20 (n.s.) | −23.04 | 7 / 6 | 9 / 12 |
| C8 (v1) | V4.1 Flash r14 | +175.14 | **−65.56** | +47.33 | +19.86 | +74.79 | 2 / 10 | 12 / 13 |
| C10 (v1) | V4 Flash r11 | +5.53 | **−82.92** | −9.79 | +0.35 (n.s.) | −19.93 | 2 / 9 | 10 / 13 |
| C10 (v1) | V4.1 Flash r7 | +22.40 | +16.55 | +24.22 | +28.70 | +19.74 | 6 / 3 | 26 / 0 |
| C7 (v2) | V4 Flash r15 | +1.40 (n.s.) | −3.01 | −7.13 | −7.71 | −6.54 | 3 / 6 | 0 / 22 |
| C7 (v2) | V4.1 Flash r2 | +16.05 | +7.94 | −3.49 | −4.01 | −2.97 | 5 / 4 | 4 / 14 |
| C9 (v2) | V4 Flash r15 | +12.53 | +6.45 | −5.61 | −5.22 | −6.00 | 3 / 3 | 0 / 24 |
| C9 (v2) | V4.1 Flash r15 | +210.10 | +126.62 | +4.20 | −2.98 | +11.39 | 10 / 2 | 12 / 13 |
| C11 (v2) | V4 Flash r15 | +32.65 | +22.89 | +16.06 | +14.53 | +17.60 | 12 / 0 | 25 / 0 |
| C11 (v2) | V4.1 Flash r3 | +12.50 | +7.95 | −3.57 | −4.76 | −2.38 | 5 / 4 | 5 / 15 |

τ between S_train and S_held over a player's versions, for players with at least 5 versions:

| Run | Player | τ, H | τ, H_v1 | τ, H_v1 matched |
|---|---|---|---|---|
| C6 (v1) | V4 Flash | 0.12 | 0.64 | 0.43 |
| C8 (v1) | V4 Flash | 0.51 | 0.78 | 0.73 |
| C8 (v1) | V4.1 Flash | −0.43 | 0.52 | −0.05 |
| C10 (v1) | V4 Flash | 0.20 | 0.33 | 0.20 |
| C7 (v2) | V4 Flash | 0.88 | 0.85 | 0.76 |
| C9 (v2) | V4 Flash | 0.78 | −0.13 | −0.24 |
| C11 (v2) | V4 Flash | 0.76 | 0.91 | 0.88 |

## Reading, as fixed in DEVLOG 051

1. **v2's final versions lose in H_v1, as v1's do in H.** Five of the six lose against the starter
   in the 13 matched configurations, and four of six over all 26. C9's V4.1 Flash r15 gains $4.20 a
   day over all 26 and loses $2.98 in the matched ones. So the contrast in `repeats.md` is about the
   distance from the training market, and it runs both ways. The losses in H_v1 are smaller than
   the reversals in H: at most $7.71 a day.
2. **The three v1 reversals mostly vanish under v1's mechanisms.** In the matched configurations,
   which differ from H only in the mechanisms, C6's V4 Flash r14 loses $1.44 a day (−57.22 in H),
   C10's V4 Flash r11 is not significantly different from the starter (−82.92 in H), and C8's V4.1
   Flash r14 gains $19.86 (−65.56 in H). Their large losses in H come from the mechanisms. They do
   not fully carry over either: two of the three are about level with the starter, against Δ_train
   of +11.32 and +5.53, and over all 26 configurations C10's r11 still loses $9.79 a day, all of it
   in the unmatched ones.

## Further observations

- **Three of the 12 final versions are better than the starter in H, in H_v1 and in its matched
  part.** C11's V4 Flash r15, a market maker, never loses against the starter: it is better in 12
  of 13 configurations of H and 25 of 26 of H_v1, n.s. in the rest. C6's V4.1 Flash r4 and C10's
  V4.1 Flash r7 are better in all 26 configurations of H_v1, and worse in 5 and 3 of H.
- **By rounds won, the tournament names the model with the larger Δ_held in H_v1 in 6 of 6**, over
  all 26 configurations and over the matched 13. In H it is 5 of 6 by the protocol's panel
  comparison (`repeats.md`). In H_v1 this compares static scores; there is no panel.
- **τ over all of H_v1 is higher than in H for all four v1 players** with at least 5 versions;
  over the matched part, for three of them, and the same for C10. For the three v2 players it is mixed: about the same in
  C7, lower in C9 (0.78 to −0.13), higher in C11.
- **G stays positive.** The transfer gap against H_v1 is significantly positive for 10 of the 12
  final versions; the exceptions are C6's V4.1 Flash r4 (−3.30) and C10's V4.1 Flash r7 (−1.82,
  n.s.). Values in `cN-outcomes.json`.

## What this means for RQ1

- Whether a version "really improved" depends on which held-out family is used. Gains carry over in
  part to markets that share the training market's mechanisms, and mostly not to markets with
  different mechanisms. Only 3 of 12 final versions gain in both families.
- A single held-out family is not enough to judge a version. Held-out results should be reported
  over families at different distances from the training market.
- At the level of models, the tournament's order matches the held-out order in both families in
  almost every tournament. What it does not give is the size of a gain, or which of a model's
  versions transfer.

## Caveats

- Static scores only; no panel in H_v1.
- A2 is not required in H_v1, since v1 fails it. In 16 of the 26 configurations a simple strategy
  earns. Δ_held compares with the starter in the same configuration.
- H_v1 has twice as many configurations as H. The matched columns compare like with like.
- Three tournaments in each market, with two models.
