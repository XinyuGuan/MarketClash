# Why V4 Flash's Round-14 Bot Beats Its Round-8 Bot

In the progress evaluation ([`c6-progress.md`](c6-progress.md)), V4 Flash's round-14 bot beat its
round-8 bot by $28.53/day head-to-head while scoring $0.83/day *less* when each traded alone. Tool:
`codeclash/arenas/marketclash/tools/matchup.py`, run inside the arena image without network, with
the tournament's engine (commit `4e51de7`), on the first 20 evaluation days (seed 1,000,000). Raw
numbers: [`c6-matchup-r14-r8.json`](c6-matchup-r14-r8.json).

| Lineup | Bot | PnL/day | At best price | Shares/day | Edge/share | Markout/share | Net/share |
|---|---|---|---|---|---|---|---|
| alone | round 8 | +14.35 | 58% of steps | 1,126 | 2.41 ticks | −0.58 | 1.83 |
| together | round 8 | **−9.01** | **25%** | **481** | 1.81 | **−1.46** | 0.35 |
| alone | round 14 | +18.78 | 76% | 2,374 | 1.01 | +0.33 | 1.34 |
| together | round 14 | +22.08 | 76% | 2,288 | 0.97 | +0.52 | 1.48 |

- **Edge/share:** what the bot earns against the previous step's mid.
- **Markout:** how the mid moves in its favour over the next 10 steps; negative means adverse
  selection.

Both bots are adaptive market makers from the same family. Round 14 quotes tighter (half-spread
1–3 ticks instead of 2–4), requotes every step instead of every second step, and quotes larger
sizes (up to 7 instead of 5). The table shows the mechanism:

1. **Price priority.** Round 14 holds the best price on 76% of steps, which pushes round 8 from 58%
   to 25% and cuts its volume by 57%.
2. **Adverse selection for the slower maker.** The uninformed flow (mostly noise traders) is filled
   by round 14 first. What still reaches round 8 is disproportionately flow that moves through round
   14's quotes, so round 8's markout worsens from −0.58 to −1.46 ticks per share and its result turns
   negative.
3. **The winner barely notices.** Round 14's volume, price priority and profit are about the same
   with or without round 8.

Of the $31/day head-to-head gap, most is round 8's loss rather than round 14's gain. The newer bot is
a stronger *competitor* for the same order flow, not a better *trader* against the market. This is a
concrete mechanism by which head-to-head progress overstates absolute progress (RQ1); it is natural
in a market, where makers compete for the same uninformed flow.

On these 20 days the round-14 bot also beats round 8 alone (+$4.4); over the 200 static evaluation
days of the progress report it trails by $0.83. The difference is day sampling.
