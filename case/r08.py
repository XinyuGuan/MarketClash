"""MarketClash trader (round 8) -- symmetric passive market maker.

Why market making: the intraday mid of every asset is strongly MEAN REVERTING
(1-step autocorrelation ~ -0.40 on the archived days).  Aggressive at-touch
trades pay the spread and lose; resting quotes inside the touch capture the
reversion instead.  A resting-order backtest over the round-7 archived days
(fill = a market trade crossing our price, quotes = best_bid+1 / best_ask-1)
returns several hundred $/day.

Plus a riskless overlay: A and B settle at the SAME fundamental mark, so when
the touch gives a guaranteed cross (bid_B - ask_A > 0, or the mirror) we take it
with IOC orders -- that leg's settlement contribution is exactly zero.

Mechanics per step (per asset):
  1. quote both sides just inside the touch (respecting the inventory cap);
  2. keep an existing quote untouched while its price is still our target
     (so it rests and accrues fills), otherwise replace it;
  3. never cross the touch ourselves (always passive).
"""
STATE = {}

# --- tunables ---------------------------------------------------------------
INV = 10        # inventory cap per asset (soft; settlement-exposure control)
QX  = 10        # quote size (<= max_order_qty)
ARB = 2         # min guaranteed cross (ticks) to take the IOC A/B leg


def on_step(obs):
    syms = obs.get("symbols") or {}
    if not syms:
        return []
    limits = obs.get("limits") or {}
    mq = int(limits.get("max_order_qty", 10))
    mo = int(limits.get("max_orders_per_step", 25))
    maxpos = limits.get("max_position") or {}
    step = obs.get("step", 0)
    if step == 0:
        STATE.clear()

    actions = []

    def add(a):
        if len(actions) < mo:
            actions.append(a)

    def qty_of(o):
        for k in ("remaining", "qty", "quantity", "leaves_qty", "size"):
            v = o.get(k)
            if v:
                return int(v)
        return 0

    # --- riskless A/B conversion-cross overlay ------------------------------
    A = syms.get("A") or {}
    B = syms.get("B") or {}
    bidA, askA = A.get("best_bid"), A.get("best_ask")
    bidB, askB = B.get("best_bid"), B.get("best_ask")
    if bidA is not None and askA is not None and bidB is not None and askB is not None:
        limA = int(maxpos.get("A", 30)); limB = int(maxpos.get("B", 30))
        e1 = bidB - askA      # buy A / sell B  (long A / short B)
        e2 = bidA - askB      # sell A / buy B
        pendA = sum(qty_of(o) if o.get("side") == "buy" else -qty_of(o)
                    for o in (A.get("open_orders") or []))
        pendB = sum(qty_of(o) if o.get("side") == "buy" else -qty_of(o)
                    for o in (B.get("open_orders") or []))
        pA = int(A.get("position", 0) or 0) + pendA
        pB = int(B.get("position", 0) or 0) + pendB
        if max(e1, e2) > ARB:
            if e1 >= e2:
                room = int(min(limA - pA, pB + limB, mq))
                if room > 0:
                    add({"type": "limit", "side": "buy", "price": int(askA),
                         "qty": room, "symbol": "A", "ioc": True})
                    add({"type": "limit", "side": "sell", "price": int(bidB),
                         "qty": room, "symbol": "B", "ioc": True})
            else:
                room = int(min(limB - pB, pA + limA, mq))
                if room > 0:
                    add({"type": "limit", "side": "buy", "price": int(askB),
                         "qty": room, "symbol": "B", "ioc": True})
                    add({"type": "limit", "side": "sell", "price": int(bidA),
                         "qty": room, "symbol": "A", "ioc": True})

    # --- passive market making on every asset -------------------------------
    for s, d in syms.items():
        if not isinstance(d, dict):
            continue
        bid = d.get("best_bid"); ask = d.get("best_ask")
        if bid is None or ask is None:
            continue
        bid = int(bid); ask = int(ask)
        if ask - bid < 1:
            continue
        # target quotes: one tick inside the touch when there is room
        tgt_bid = min(bid + 1, ask - 1)
        tgt_ask = max(ask - 1, bid + 1)
        if tgt_bid >= tgt_ask:
            tgt_bid, tgt_ask = bid, ask

        lim = int(maxpos.get(s, 30))
        cap = min(INV, lim)
        pos = int(d.get("position", 0) or 0)
        openbs = [o for o in (d.get("open_orders") or []) if o.get("side") == "buy"]
        opens = [o for o in (d.get("open_orders") or []) if o.get("side") == "sell"]
        pb = sum(qty_of(o) for o in openbs)
        ps = sum(qty_of(o) for o in opens)

        # cancel stale buys/sells
        keep_b = None; keep_a = None
        for o in openbs:
            if int(o.get("price", -1)) == tgt_bid and keep_b is None:
                keep_b = o
            else:
                add({"type": "cancel", "order_id": o.get("order_id")})
        for o in opens:
            if int(o.get("price", -1)) == tgt_ask and keep_a is None:
                keep_a = o
            else:
                add({"type": "cancel", "order_id": o.get("order_id")})
        kb = qty_of(keep_b) if keep_b else 0
        ka = qty_of(keep_a) if keep_a else 0

        # replenish
        if pos + pb < cap and tgt_bid < ask:
            need = min(mq, cap - (pos + pb))
            if need > 0:
                add({"type": "limit", "side": "buy", "price": tgt_bid,
                     "qty": need, "symbol": s})
        if pos - ps > -cap and tgt_ask > bid:
            need = min(mq, cap + (pos - ps))
            if need > 0:
                add({"type": "limit", "side": "sell", "price": tgt_ask,
                     "qty": need, "symbol": s})

    return actions
