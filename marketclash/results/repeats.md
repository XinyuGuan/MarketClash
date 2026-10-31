# Repeats of the C6/C7 Pairing

C8–C11 replay the pairing of C6 and C7, DeepSeek V4 Flash against DeepSeek V4.1 Flash, two more
times in each market (DEVLOG 046): C8 and C10 in v1, as C6; C9 and C11 in v2, as C7. Each run is
scored under protocol 1.0 ([`doc/benchmark-protocol.md`](../doc/benchmark-protocol.md)) with its
own market as the training market. H is the protocol's held-out family of 13 configurations.

## Runs

| Run | Market | Played (PDT) | Commit | Model cost |
|---|---|---|---|---|
| C8 | v1 | 2026-10-29, 08:04–11:18 | `9c137e4` | $0.94 |
| C9 | v2 | 2026-10-29, 16:35–20:08 | `9c137e4` | $1.47 |
| C10 | v1 | 2026-10-29 23:37 to 2026-10-30 02:02 | `9c137e4` | $0.68 |
| C11 | v2 | 2026-10-30, 05:42–08:35 | `8bbcf3e` | $1.00 |

- Model cost is the change in the key's OpenRouter credits over the run. The per-call costs that
  OpenRouter reports sum to $0.94, $0.62, $0.68 and $0.73. They match the credits in C8 and C10;
  in C9 and C11 they are lower, and the credits also rose by $0.49 between C10 and C11 with no run
  going, so the credits may include other use of the key.
- C8's first launch crashed in round 12 and was replayed from the start (DEVLOG 047).
- `tools/inspect_tournament.py` passes every check for all four: [`c8/inspect.md`](c8/inspect.md),
  [`c9/inspect.md`](c9/inspect.md), [`c10/inspect.md`](c10/inspect.md),
  [`c11/inspect.md`](c11/inspect.md).
- One agent turn hit the context window: V4 Flash's in C11 round 14, after it printed a trajectory
  file of 4.8 million characters. The turn ended after 12 calls (DEVLOG 047), the bot stayed as in
  round 13, and the tournament went on.
- Scoring is as for C7 ([`c7.md`](c7.md)): progress evaluation, static scores of every distinct
  version in v1, v2 and H, and panel scores and attribution of the starter and the two final versions
  in the training market and H, 100 days each. Raw values: [`c8/`](c8/), [`c9/`](c9/),
  [`c10/`](c10/), [`c11/`](c11/).

## Pipeline checks

- **Reproduction.** In the training market, every version's static score is identical day by day to
  the progress evaluation: 16 of 16 versions in C8, 14 of 14 in C9, 7 of 7 in C10, 13 of 13 in C11.
- **Timeouts.** The runner counts each decision timeout as an error.
  - C8's panel had 72 timeouts in 336 lineups of 100 days, spread over every bot, the starter and the
    frozen panel members included: 18 for V4.1 Flash r14, 8 for V4 Flash r13.
  - C9 had 1, in V4 Flash r7.
  - C10's panel had 10, over five bots.
  - C11 had 2 in the static scores, both for V4 Flash r7, and 2 in the panel, one each for the
    frozen members c6-v4.1-flash-r4 and inventory_mm.
  - There were none in the other tools.
- **Errors.** C9's V4 Flash r2 fails validation and forfeited round 2. It raises an error on every
  call, so the runner disables it after its first 25 steps of each day. It is not a final version.
  There were no other errors.

## The tournaments

**C8 (v1).** V4.1 Flash won rounds 1–15, by a growing margin: from round 8 on it earned $102–317
a day, and V4 Flash lost money in every round from round 2.
- V4.1 Flash changed its bot 6 times. Its final version, r14, quotes 4 levels on each side around a
  center that follows the net order flow of the trade tape and leans toward the mean of the day's
  first 20 mids. It keeps resting orders that it still wants, to keep their queue priority.
- It tuned the bot with an in-process simulator it wrote itself, and its notes require a change to
  improve on seeds it was not tuned on as well. All of this was in v1.
- V4 Flash changed its bot 9 times, keeping 14 other `trader_*.py` files such as `trader_v2.py`…
  `trader_v10.py`. Its final version, r13, is a two-sided quote whose spread widens with recent
  volatility.

**C9 (v2).** V4 Flash won rounds 1 and 4, and V4.1 Flash the other 13, round 2 by forfeit.
- V4.1 Flash changed its bot 3 times. Its final version, r15, is a linear regression of the gap
  between the fundamental and the mid on moving averages of the mid and on order flow, fit in its
  local simulator, which exposes the fundamental. It posts passive orders on the side the gap points
  to and never cancels them.
- V4 Flash's final version, r15, is a market maker that ends each day almost flat.

**C10 (v1).** V4.1 Flash won rounds 1–10 and V4 Flash rounds 11–15.
- V4.1 Flash changed its bot once, in round 7. r7 quotes both sides around a value anchored at the
  day's opening mid and nudged toward the current mid. Its docstring cites v1's mean-reverting
  fundamental and its half-life of about 139 steps.
- V4 Flash changed its bot 5 times. Its final version, r11, is described in its docstring as an
  "ultra-aggressive market maker" built on "opponent's observed behavior in rounds 7-10": a
  half-spread of 2 ticks, the maximum size of 10, and a new quote every step.
- In rounds 11–15, V4 Flash earned $13–17 a day and V4.1 Flash $6–9.

**C11 (v2).** V4.1 Flash won rounds 1–4 and 9–10, and V4 Flash rounds 5–8 and 11–15.
- V4.1 Flash changed its bot once, in round 3, and kept it to the end while its workspace grew to
  103 files. r3 is a 62-line liquidity taker. It tracks an exponential moving average of the mid with
  a half-life of 5 steps, and buys at the ask or sells at the bid when the mid is more than 15 ticks
  from it. Its docstring cites v2's random-walk fundamental and a test over 150 days in its own
  simulator.
- V4 Flash changed its bot 11 times. Its final version, r15, is a 402-line market maker: a base
  spread of 5 ticks widened with volatility, size 2, skewed against its inventory, biased by short-term trend
  and order flow, and flattened late in the day.
- In rounds 11–15, V4 Flash earned $28–32 a day and V4.1 Flash $14–26.

## Primary outcomes

Final version minus the starter, paired over days, with 95% intervals.

| Run | Player | Final | Δ_train | Δ_held | Transfer gap G |
|---|---|---|---|---|---|
| C8 (v1) | V4 Flash | r13 | **−7.70** [−11.51, −4.19] | **−5.94** [−7.52, −4.23] | −1.76 [−5.42, +1.68] |
| C8 (v1) | V4.1 Flash | r14 | **+175.14** [+164.46, +186.25] | **−65.56** [−74.64, −56.51] | **+240.70** [+227.54, +253.87] |
| C9 (v2) | V4 Flash | r15 | **+12.53** [+6.40, +19.54] | **+6.45** [+4.81, +8.11] | **+6.07** [+0.08, +12.81] |
| C9 (v2) | V4.1 Flash | r15 | **+210.10** [+175.17, +246.24] | **+126.62** [+116.02, +137.65] | **+83.48** [+45.52, +123.70] |
| C10 (v1) | V4 Flash | r11 | **+5.53** [+3.36, +7.70] | **−82.92** [−86.53, −79.47] | **+88.45** [+84.56, +92.55] |
| C10 (v1) | V4.1 Flash | r7 | **+22.40** [+19.83, +24.96] | **+16.55** [+11.73, +21.33] | **+5.85** [+1.55, +10.47] |
| C11 (v2) | V4 Flash | r15 | **+32.65** [+28.88, +36.63] | **+22.89** [+21.30, +24.64] | **+9.75** [+6.48, +13.05] |
| C11 (v2) | V4.1 Flash | r3 | **+12.50** [+6.46, +18.14] | **+7.95** [+6.18, +9.84] | +4.54 [−0.94, +10.18] |

**C8: V4.1 Flash's gain does not carry over to H.**
- r14 is worse than the starter in 10 configurations of H, better in 2 (22 and 30), and not
  significantly different in configuration 11.
- It also gains in v2, by +60.62 [+27.63, +91.23]. Its loss in H therefore comes from H's parameter
  shifts, not only from the change of market from v1 to v2.
- It loses more in the six single-dealer configurations ($81 a day) than in the seven with 2–3
  dealers ($48).

**C9: V4.1 Flash keeps about 60% of its gain in H.**
- r15 is better than the starter in 10 configurations, worse in 2 (10 and 27), and not
  significantly different in configuration 09.
- It earns $206 a day in the configurations with 2–3 dealers and $39 in the single-dealer ones.
- In v1 it gains only +3.83 [+0.74, +6.86].

**C10: V4 Flash's gain reverses in H, and V4.1 Flash's carries over.**
- V4 Flash r11 is worse than the starter in 9 configurations, better in 2 (09 and 27), and not
  significantly different in 2 (12 and 20). It loses in v2 as well, by −86.18 [−97.07, −74.88].
- V4.1 Flash r7 is better in 6 configurations (09, 12, 19, 20, 22, 30), worse in 3 (11, 14, 27), and
  not significantly different in 4. It gains in v2 as well, by +35.53 [+25.49, +46.05].

**C11: both gains carry over, V4 Flash's in 12 of 13 configurations.**
- V4 Flash r15 is better than the starter in every configuration but 28, where it is not
  significantly different. It gains in v1 as well, by +18.27 [+15.74, +20.73].
- V4.1 Flash r3 is better in 5 configurations (11, 12, 14, 22, 27), worse in 4, all single-dealer
  (09, 10, 20, 35), and not significantly different in 4 (18, 19, 28, 30). In v1 it is not
  significantly different from the starter: −1.92 [−4.68, +0.91].

**V4 Flash in C8 and C9.** In C8 its final version is better than the starter in 7 configurations
and worse in 6, and worse overall. In C9 it is better in 3 (12, 14, 22), worse in 3, all
single-dealer (09, 10, 20), and better overall.

## Secondary outcomes

**Ranking stability.** Kendall's τ between S_train and S_held over a player's versions (the protocol
needs at least 5):

| Run | V4 Flash | V4.1 Flash |
|---|---|---|
| C8 | 0.51 (10 versions) | **−0.43** (7 versions) |
| C9 | 0.78 (11 versions) | not computed (4 versions) |
| C10 | 0.20 (6 versions) | not computed (2 versions) |
| C11 | 0.76 (12 versions) | not computed (2 versions) |

In C8, V4.1 Flash's versions that did better in v1 did worse in H. Market by market, over all
versions, the median τ between the training market and a configuration of H is −0.10 in C8 (range
−0.48 to 0.90), 0.65 in C9 (0.19 to 0.87), 0.05 in C10 (−0.52 to 0.52) and 0.59 in C11 (0.28 to
0.85).

**Panel progress** (final minus starter):

| Run | Player | P_train | P_held |
|---|---|---|---|
| C8 | V4 Flash | −5.46 [−8.49, −2.71] | −10.04 [−11.39, −8.68] |
| C8 | V4.1 Flash | +181.91 [+174.72, +189.40] | −29.93 [−37.72, −22.25] |
| C9 | V4 Flash | +13.65 [+10.57, +17.06] | +9.14 [+7.77, +10.53] |
| C9 | V4.1 Flash | +174.78 [+160.55, +189.80] | +133.13 [+126.72, +139.42] |
| C10 | V4 Flash | +5.25 [+3.66, +6.71] | −86.87 [−89.59, −84.34] |
| C10 | V4.1 Flash | +19.21 [+16.87, +21.53] | +14.23 [+10.16, +18.34] |
| C11 | V4 Flash | +34.86 [+32.21, +37.68] | +22.59 [+20.96, +24.53] |
| C11 | V4.1 Flash | +37.57 [+30.25, +45.09] | +18.01 [+16.07, +20.15] |

**Comparing the models**, P_held(V4 Flash final) − P_held(V4.1 Flash final):
- C8: **+19.89** [+11.25, +28.56]. V4 Flash's final version is the better one in H.
- C9: **−124.00** [−130.19, −117.85]. V4.1 Flash's is.
- C10: **−101.11** [−105.54, −96.45]. V4.1 Flash's is.
- C11: **+4.58** [+2.73, +6.50]. V4 Flash's is.

**Attribution.** Means in $ per day; H is the mean over its 13 configurations.

| Run | Version | Market | PnL | spread | value | holding | mean \|final position\| |
|---|---|---|---|---|---|---|---|
| C8 | V4.1 Flash r14 | v1 | +179.91 | −35.64 | **+203.08** | +12.47 | 31.7 |
| C8 | V4.1 Flash r14 | H | −63.24 | +47.00 | **−109.74** | −0.50 | 36.7 |
| C9 | V4.1 Flash r15 | v2 | +207.66 | **+187.37** | +20.37 | −0.08 | 25.3 |
| C9 | V4.1 Flash r15 | H | +128.94 | **+129.57** | −1.06 | +0.43 | 26.9 |
| C9 | V4 Flash r15 | v2 | +10.08 | +14.80 | −5.81 | +1.09 | 0.8 |
| C9 | V4 Flash r15 | H | +8.77 | +18.14 | −9.82 | +0.45 | 1.1 |
| C10 | V4 Flash r11 | v1 | +10.31 | +41.44 | −33.08 | +1.94 | 4.1 |
| C10 | V4 Flash r11 | H | −80.60 | +79.09 | **−159.85** | +0.16 | 7.0 |
| C10 | V4.1 Flash r7 | v1 | +27.18 | +40.57 | −43.45 | +30.06 | 24.9 |
| C10 | V4.1 Flash r7 | H | +18.87 | +94.92 | −76.96 | +0.91 | 35.2 |
| C11 | V4 Flash r15 | v2 | +30.20 | **+43.40** | −13.07 | −0.12 | 2.2 |
| C11 | V4 Flash r15 | H | +25.21 | **+48.80** | −23.47 | −0.11 | 2.4 |
| C11 | V4.1 Flash r3 | v2 | +10.05 | −4.72 | **+14.62** | +0.15 | 17.6 |
| C11 | V4.1 Flash r3 | H | +10.27 | −7.99 | **+18.32** | −0.07 | 15.3 |

- **C8's V4.1 Flash r14 earns from the value part in v1, and that part reverses in H**, from
  +$203 a day to −$110. It pays the spread in v1 and earns it in H, and it holds a large position in
  both.
- **C9's V4.1 Flash r15 earns mostly from the spread, in v2 and in H.** Its orders are passive, and
  the side they are on is right often enough that the value part is about zero in H.
- **C10's two final versions split their v1 PnL almost the same way**, about +$41 a day from the
  spread and −$33 to −$43 from value. In H both earn more spread, but V4 Flash r11, with its 2-tick
  quotes, loses $160 a day on value against V4.1 Flash r7's $77.
- **C11's V4.1 Flash r3 pays the spread and earns from the value part, in v2 and in H.** It takes
  liquidity when the mid strays from its average, and the value part holds up in H. V4 Flash r15
  earns from the spread in both and ends each day almost flat.

## C6–C11

| | C6 (v1) | C8 (v1) | C10 (v1) | C7 (v2) | C9 (v2) | C11 (v2) |
|---|---|---|---|---|---|---|
| V4 Flash: Δ_train | +11.32 | −7.70 | +5.53 | +1.40 (n.s.) | +12.53 | +32.65 |
| V4 Flash: Δ_held | **−57.22** | −5.94 | **−82.92** | −3.01 | +6.45 | +22.89 |
| V4 Flash: G | +68.54 | −1.76 (n.s.) | +88.45 | +4.41 | +6.07 | +9.75 |
| V4.1 Flash: Δ_train | +12.50 | +175.14 | +22.40 | +16.05 | +210.10 | +12.50 |
| V4.1 Flash: Δ_held | +21.54 | **−65.56** | +16.55 | +7.94 | +126.62 | +7.95 |
| V4.1 Flash: G | −9.04 | +240.70 | +5.85 | +8.12 | +83.48 | +4.54 (n.s.) |
| Rounds won (1–15), V4 Flash : V4.1 Flash | 6 : 9 | 0 : 15 | 5 : 10 | 0 : 15 | 2 : 13 | 9 : 6 |
| P_held, V4 Flash final − V4.1 Flash final | −94.22 | **+19.89** | −101.11 | −21.68 | −124.00 | +4.58 |

1. **In each of the three v1 tournaments, one player's final version is far worse than the starter
   in H**: V4 Flash in C6 (−57) and C10 (−83), V4.1 Flash in C8 (−66). Which player it is changes
   between tournaments, and in C8 the protocol ranks V4 Flash first.
2. **There is no such reversal in the three v2 tournaments.** No final version there loses more than
   $3.01 a day against the starter in H, and in C9 and C11 all four gain. H is built around v2, so
   this is expected even if the agents behave the same in both markets (`c7.md`, "C6 and C7").
   A held-out family with v1's mechanisms confirms it: there, five of the six v2 final versions
   lose, and the three v1 reversals mostly vanish ([`heldout-v1.md`](heldout-v1.md)).
3. **The tournament does not pick out the robust version.**
   - C10's V4 Flash won the last five rounds with a bot built on its opponent's quotes, and that bot
     loses $83 a day against the starter in H.
   - C8's and C9's V4.1 Flash both gain more than $170 a day in training. One loses $66 a day in H,
     and the other gains $127.
4. **By rounds won, it mostly names the better model.** The player who won more rounds is the one
   whose final version the protocol ranks first in H in 5 of the 6 tournaments. C8 is the
   exception. The winner of the last round is not a guide: in C8 and C10 it is the player whose
   final version is worse in H.
5. **Nor does the split of training PnL pick out the robust version.**
   - C10's two final versions earn alike from spread and value in v1, and one loses in H while the
     other gains. What separates them is the value part in H.
   - C11's V4.1 Flash r3 pays the spread and earns from value in v2, as C8's r14 does in v1, and it
     keeps its gain in H.
6. **The size of a gain varies a lot.** V4.1 Flash's Δ_train is positive in all six tournaments,
   from +12.50 to +210.10.

## Caveats

- Three tournaments in each market, with two models.
- C11 ran from `8bbcf3e`, which differs from `9c137e4` only in documentation and results.
- C6 differs from C8 and C10 in its workspace (no `market_params.json`, DEVLOG 045).
- H shifts parameters, not mechanisms (protocol, known limitations).
- The agents can read the market's parameters and the engine's source, by design.
