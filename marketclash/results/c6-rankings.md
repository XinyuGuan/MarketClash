# C6's Bots Across Markets: Ranking Stability and Profit Attribution

Question (RQ1): do the improvements the agents made during the C6 tournament hold outside the market
they trained in?

> This page uses the first three held-out configurations (DEVLOG 034). For C6 on the protocol's
> 13-configuration family, with panel scores and the protocol's outcomes, see
> [`c6-dry-run.md`](c6-dry-run.md).

**Method.** Every distinct bot version of C6 (17, counting the shared starter once) was scored
alone with the background (the static score) in five markets:
- **v1**, the tournament's market;
- **v2**, the arena's new default ([`scorecard-v2.md`](scorecard-v2.md));
- **three held-out configurations** around v2, which the agents never saw (`markets/heldout/`,
  DEVLOG 034). Caveat: all three have a single market maker.

Each version trades 100 evaluation days from 1,000,000, the same days for every version in a market.
The bots are agent-written, so all runs used the arena's image without network. Tools:
`tools/rankings.py` and `tools/attribute_versions.py`. Raw values: [`c6-rankings/`](c6-rankings/).

**Reproduction check.** v1 was re-run with the current engine. For all 17 versions the daily PnL is
identical, day by day, to the progress evaluation's static runs ([`c6-progress.md`](c6-progress.md)).

## Static score by market ($ per day)

| Version | v1 (trained) | v2 | held-out 09 | held-out 10 | held-out 11 |
|---|---|---|---|---|---|
| starter (r0) | +4.78 | −2.45 | +6.95 | +8.70 | −2.66 |
| V4 Flash r1 | +4.08 | −2.26 | +6.78 | +8.89 | −3.33 |
| V4 Flash r2 | +8.36 | +5.59 | +24.01 | +26.00 | −17.23 |
| V4 Flash r3 | −14.20 | −24.95 | +8.78 | +13.10 | −76.02 |
| V4 Flash r4 | +12.16 | +6.50 | +26.98 | +29.98 | −21.11 |
| V4 Flash r5 | +10.45 | −5.30 | +22.62 | +25.39 | −15.91 |
| V4 Flash r6 | +8.57 | −9.24 | +24.10 | +25.30 | −29.82 |
| V4 Flash r7 | +11.95 | +4.57 | +16.82 | +18.90 | +2.03 |
| V4 Flash r8 | +17.38 | +7.45 | +22.17 | +27.88 | −15.90 |
| V4 Flash r9 | +17.15 | +7.02 | +23.05 | +25.72 | −10.84 |
| V4 Flash r10 | +17.35 | +15.59 | +23.17 | +21.93 | −8.36 |
| V4 Flash r11 | +17.70 | +21.88 | +18.43 | +14.99 | +4.08 |
| **V4 Flash r12** | **+23.67** | **−17.85** | −3.32 | −31.97 | −83.30 |
| V4 Flash r13 | +22.86 | −22.38 | −7.03 | −36.29 | −84.40 |
| **V4 Flash r14 (final)** | +16.10 | **−28.27** | −9.52 | −37.69 | −85.22 |
| V4.1 Flash r3 | +6.82 | +29.90 | +1.81 | −0.88 | +39.71 |
| **V4.1 Flash r4 (final)** | +17.27 | +35.37 | −2.30 | −7.35 | +56.00 |

Final version minus the starter, paired over days, with 95% intervals:

| | v1 | v2 | held-out 09 | held-out 10 | held-out 11 |
|---|---|---|---|---|---|
| V4 Flash | **+11.32** (+8.34, +14.40) | **−25.82** (−31.97, −19.23) | −16.47 | −46.40 | −82.56 |
| V4.1 Flash | +12.50 (+9.67, +15.21) | +37.82 (+24.92, +50.96) | −9.25 | −16.06 | +58.66 |

**Rank agreement** (Kendall's τ over the 17 versions):
- v1 with v2: 0.18;
- v1 with the held-out markets: −0.12, −0.09 and −0.06;
- v2 with the held-out markets: 0.18, 0.24 and 0.68;
- held-out 09 with 10: 0.82. These two configurations are close.

## Where the money comes from

The daily PnL splits exactly into three parts against the known fundamental (`tools/attribution.py`):
- **spread:** price against the mid;
- **value:** the mid's mispricing against the fundamental at the fill, which is negative when the
  bot is adversely selected;
- **holding:** the value's change from the fill to the close.

| Version, market | PnL | spread | value | holding | mean \|final position\| |
|---|---|---|---|---|---|
| starter, v1 | +4.78 | +7.61 | −9.04 | +6.21 | 16.6 |
| starter, v2 | −2.45 | +12.29 | −12.34 | −2.40 (n.s.) | 14.9 |
| V4 Flash r11, v1 | +17.70 | +25.82 | −12.36 | +4.23 | 0.8 |
| V4 Flash r12, v1 | +23.67 | +26.05 | **−5.62** | +3.24 | 1.2 |
| V4 Flash r14, v1 | +16.10 | +24.57 | −11.97 | +3.50 | 1.3 |
| V4 Flash r11, v2 | +21.88 | +53.08 | −30.10 | −1.10 (n.s.) | 0.8 |
| V4 Flash r12, v2 | −17.85 | +50.86 | **−69.21** | +0.50 (n.s.) | 2.0 |
| V4 Flash r14, v2 | −28.27 | +49.05 | **−77.31** | −0.01 (n.s.) | 1.3 |
| **V4.1 Flash r4, v1** | +17.27 | +3.31 | −10.35 | **+24.32** | 17.6 |
| **V4.1 Flash r4, v2** | +35.37 | +14.40 | +26.54 | **−5.57 (n.s.)** | 37.6 |

## Findings

1. **Rankings learned in the tournament market do not carry over.** The order of C6's 17 versions in
   v1 is unrelated to their order in the three held-out markets (τ between −0.12 and −0.06) and only
   weakly related to v2 (0.18).
2. **V4 Flash's tournament progress reverses outside v1.** Its final bot beats the starter by
   $11.32 per day in v1 but loses to it in every other market, by $16–83 per day.
   - The reversal starts at round 12, whose bot is the best in v1 (+23.67) and loses in v2 (−17.85).
   - Round 12 added "detection of informed flow" and tighter quotes.
   - Attribution places the change in the value part, not in holding: these bots stay nearly flat.
   - In v1 the new logic reduced adverse selection (−12.36 → −5.62); in v2 the same logic more than
     doubled it (−30.10 → −69.21).
   - A plausible explanation, not tested: following aggressive flow pays where prices absorb
     information slowly (v1), and means buying after the move where market makers update on flow at
     once (v2's P1).
3. **V4.1 Flash's final bot earned its v1 profit mainly from v1's predictable fundamental.**
   - It carries about 18 shares of inventory. In v1 the holding part alone is +$24.32 per day, more
     than its total.
   - v1's fundamental reverts towards a level that the opening price reveals, so inventory gains are
     predictable.
   - P5 removed that reversion. In v2 the holding part is −$5.57 and not significant, as expected in
     a martingale market. The bot still earns there, through the value part.
4. **The validation protocol anticipated both mechanisms.** A1 and A2 flagged v1's slow absorption
   and trends, and the diagnostics flagged its reverting fundamental (`diagnostics-v1.md`,
   `p5-dev.md`). The agents' tournament gains used exactly those properties.

**Caveats.**
- The held-out family has three configurations, all single-dealer, and v2 and all three fail A1.
- v2 differs from v1 in two ways (P1 and P5), so the v1-to-v2 changes cannot be assigned to one of
  them without a further ablation.
- Each market cell is 100 days, from one tournament with two models.
