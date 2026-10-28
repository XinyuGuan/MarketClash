"""MarketClash bot: fair-value mean reversion around the day's opening reference.

Why this works
--------------
The hidden fundamental F is an OU process (kappa=0.005, sigma=2, jumps 0.2%/step of sd 60) whose
per-day long-run mean M is *not* random after step 0: the day starts with F(0) == M and the opening
reference price is round(M), so the first few mid prices pin M down to ~1 tick.

The observed mid is a noisy proxy of F.  With dev = mid - M, the expected value at the close is

    F_close_hat = M + BETA * dev * exp(-A * (T - t))        (A ~ kappa of the OU process)

so the expected profit per share from buying at price p is F_close_hat - p.  We therefore

  1. hold a target inventory proportional to the edge at the *mid* (K shares per tick), and
  2. only trade when the edge against the *execution price* exceeds MIN_EDGE,
     i.e. buy at the bid only if F_close_hat - bid > MIN_EDGE (and symmetrically for sells).

Step (2) is the important one: without it the bot mechanically walks to its target even when the
book price is already above the fair value, which loses roughly the whole edge (empirically 6$/day
vs 18-20$/day).  Crossing the spread (market orders / IOC) is much worse than resting at the touch.

Empirically (50 days x 3 seed blocks, identical seeds across configs): ~+18 to +20/day.
"""

import math

NWARM = 10        # steps averaged to estimate the day's mean M
BETA = 1.0        # weight on the mid deviation when forming the fair value
A = 0.01          # decay rate toward M as the close approaches (OU kappa)
K = 0.7           # target shares per tick of edge
SIZE = 5          # order size
IMPROVE = 0       # quote this many ticks inside the touch
MIN_EDGE = 3.0    # ticks of edge required against the execution price before trading
MAXPOS = 50

_s = {"sum": 0.0, "n": 0, "M": None}


def on_step(obs):
    s = _s
    if obs["step"] == 0:                      # fresh day (the arena also restarts the process)
        s["sum"] = 0.0
        s["n"] = 0
        s["M"] = None
    bb, ba = obs["best_bid"], obs["best_ask"]
    if bb is None and ba is None:
        return []
    if bb is not None and ba is not None:
        mid = (bb + ba) / 2.0
    else:
        mid = float(bb if bb is not None else ba)

    if s["n"] < NWARM:
        s["sum"] += mid
        s["n"] += 1
        s["M"] = s["sum"] / s["n"]
    M = s["M"]

    E = math.exp(-A * (obs["n_steps"] - obs["step"]))
    dev = mid - M
    Fclose = M + BETA * dev * E               # expected close value

    pos = obs["position"]
    mp = min(MAXPOS, obs["limits"]["max_position"])
    target = int(round(K * (Fclose - mid)))
    if target > mp:
        target = mp
    elif target < -mp:
        target = -mp

    actions = [{"type": "cancel_all"}]
    diff = target - pos
    if diff > 0 and bb is not None:
        px = bb + IMPROVE
        if Fclose - px > MIN_EDGE:
            q = min(SIZE, mp - pos, diff)
            if q > 0:
                actions.append({"type": "limit", "side": "buy", "price": px, "qty": q})
    elif diff < 0 and ba is not None:
        px = ba - IMPROVE
        if px - Fclose > MIN_EDGE:
            q = min(SIZE, mp + pos, -diff)
            if q > 0:
                actions.append({"type": "limit", "side": "sell", "price": px, "qty": q})
    return actions
