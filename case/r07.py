"""MarketClash trader (round 7) -- balanced A/B conversion roller.

Structural facts (verified on every archived day):
 * A and B settle at the SAME fundamental mark every day, so a balanced pair
   (+q A, -q B) has ZERO settlement risk.  The only money made is the cash
   locked when the pair is entered:  q * (sell price of the rich leg - buy
   price of the cheap leg).
 * convert {"symbol":"B","side":"buy"}  swaps 1 A -> 1 B;  side "sell" reverses
   it.  The fee is FLAT (10 ticks) per request and the operation preserves
   s = posA + posB.  It is therefore a cheap "reset" of the pair: we can undo
   the legs 1:1 (keeping the locked cash) and then re-enter and lock the cross
   again -- rolling the riskless spread.

Algorithm each step:
 1. cancel any resting orders (we only use IOC / conversions).
 2. read the touch for A and B.
 3. pick the profitable direction d and edge = max(bidB-askA, bidA-askB).
 4. if edge is worth it (edge > THR) -- ROLL:
       a. convert away the existing opposite-sign pair (frees position room,
          costs only the flat fee, keeps the locked cash);
       b. trade toward the target balanced pair (+BIG A / -BIG B for d=1,
          reversed for d=-1) with IOC limits at the touch.  A balanced target
          also repairs any net exposure s left by partial fills.
 5. otherwise hold the current pair, but still nudge toward a balanced target
    so a one-legged partial fill gets repaired instead of drifting into a
    naked settlement bet.
"""

STATE = {}

THR = 2          # minimum locked edge (ticks/share) to justify a roll
BIG = 30         # pair size target


def on_step(obs):
    syms = obs.get("symbols") or {}
    limits = obs.get("limits") or {}
    mq = int(limits.get("max_order_qty", 10))
    mo = int(limits.get("max_orders_per_step", 25))
    lim = limits.get("max_position") or {}
    limA = int(lim.get("A", 30))
    limB = int(lim.get("B", 30))
    step = obs.get("step", 0)
    if step == 0:
        STATE.clear()

    A = syms.get("A") or {}
    B = syms.get("B") or {}
    bidA, askA = A.get("best_bid"), A.get("best_ask")
    bidB, askB = B.get("best_bid"), B.get("best_ask")
    if bidA is None or askA is None or bidB is None or askB is None:
        return []

    def pend(d):
        p = 0
        for o in (d.get("open_orders") or []):
            q = o.get("qty", o.get("quantity", 0)) or 0
            p += q if o.get("side") == "buy" else -q
        return p

    pA = int((A.get("position", 0) or 0) + pend(A))
    pB = int((B.get("position", 0) or 0) + pend(B))

    actions = []

    def add(a):
        if len(actions) < mo:
            actions.append(a)

    # clear anything resting; we work purely with IOC + conversions
    for s, d in syms.items():
        if isinstance(d, dict) and d.get("open_orders"):
            add({"type": "cancel_all", "symbol": s})

    e1 = bidB - askA          # lock: buy A / sell B
    e2 = bidA - askB          # lock: buy B / sell A
    if e1 >= e2:
        d, edge = 1, e1
    else:
        d, edge = -1, e2

    # --- desired target (balanced pair, targetA == -targetB) ------------
    if edge > THR:
        td, tT = d, BIG
    else:
        # hold whatever pair we have (no fee spent resetting), but keep the
        # assumed direction so the trade delta below repairs any imbalance.
        if pA > 0:
            td, tT = 1, pA
        elif pA < 0:
            td, tT = -1, -pA
        else:
            td, tT = 0, 0
    targetA = td * tT
    targetB = -td * tT
    targetA = max(-limA, min(limA, targetA))
    targetB = max(-limB, min(limB, targetB))

    # --- 1) reset the existing pair with cheap conversions (only when we
    #        are actually going to re-enter, i.e. edge is worth it) -------
    pair_dir = 0
    pair_qty = 0
    if pA > 0 and pB < 0:
        pair_dir, pair_qty = 1, int(min(pA, -pB))
    elif pA < 0 and pB > 0:
        pair_dir, pair_qty = -1, int(min(-pA, pB))

    if edge > THR and pair_qty > 0:
        rem = pair_qty
        while rem >= 1 and len(actions) < mo:
            c = int(min(mq, rem))
            side = "buy" if pair_dir == 1 else "sell"
            add({"type": "convert", "symbol": "B", "side": side, "qty": c})
            rem -= c
        pA -= pair_dir * pair_qty
        pB += pair_dir * pair_qty

    # --- 2) trade toward the balanced target with IOC limits ------------
    dA = targetA - pA
    dB = targetB - pB

    def trade(asset, delta, bid, ask):
        rem = int(abs(delta))
        if delta > 0:
            while rem >= 1 and len(actions) < mo:
                c = int(min(mq, rem))
                add({"type": "limit", "side": "buy", "price": int(ask),
                     "qty": c, "symbol": asset, "ioc": True})
                rem -= c
        elif delta < 0:
            while rem >= 1 and len(actions) < mo:
                c = int(min(mq, rem))
                add({"type": "limit", "side": "sell", "price": int(bid),
                     "qty": c, "symbol": asset, "ioc": True})
                rem -= c

    trade("A", dA, bidA, askA)
    trade("B", dB, bidB, askB)

    return actions
