"""MarketClash trader - round 11 improved version.

Strategy: Adaptive market maker with:
1. Quote every step for maximum fill opportunities
2. Dynamic spread with volatility adjustment and inventory management
3. Trend detection to avoid adverse selection during large moves
4. Order book imbalance and trade flow analysis for fine-tuning
5. Mean reversion signal to avoid chasing extremes
6. Stop-loss mechanism for aggressive position reduction
7. Early endgame flattening with progressive urgency
8. Position-based quoting limits
9. Dynamic sizing: larger in calm/stable, smaller in volatile
10. PnL-aware urgency: more aggressive flattening when losing money

Key improvements from round 10 (which already beat round 9):
- Earlier endgame start (280 vs 260) with market orders from 30 steps (was 15)
- Fixed stop-loss: don't place counter-productive opposite side orders
- Added support/resistance levels from intraday range
- Added trend reversal detection for faster exit from losing trends
- Lower stop-loss thresholds (30/20 vs 35/25) with larger exit quantities (10 vs 7)
- Better quote placement to avoid crossing the spread
- More aggressive endgame market order sizing
"""

import sys
from collections import deque

# ---------------------------------------------------------------------------
# Parameters
# ---------------------------------------------------------------------------
HALF_SPREAD_BASE = 4
MIN_HALF_SPREAD = 2
MAX_HALF_SPREAD = 12
VOL_ALPHA = 0.15

QUOTE_EVERY = 1

BASE_SIZE = 3
MAX_SIZE = 7

SKEW_FACTOR = 0.50
MAX_SKEW_RATIO = 0.80

TREND_LOOKBACK = 10
TREND_ENTRY = 5
TREND_ENTRY_HIGH = 10
TREND_EXIT = 3

IMBALANCE_THRESH = 0.60
TREND_WINDOW = 20

MR_WINDOW = 40
MR_ENTRY = 12
MR_STRONG = 20

ENDGAME_START = 280
ENDGAME_TARGET = 0
ENDGAME_MARKET_CLOSE = 30

MAX_TREND_POS = 28

STOP_LOSS_POS = 30
STOP_LOSS_WARN = 20
MAX_STOP_LOSS_QTY = 10

MAX_LONG_POS_QUOTE = 40
MAX_SHORT_POS_QUOTE = -40
MAX_LONG_POS_SELL_ONLY = 30
MAX_SHORT_POS_BUY_ONLY = -30

VOL_SCALE_LOW = 1.2
VOL_SCALE_HIGH = 3.0

# Round 11 new parameters
SUPPORT_RESISTANCE_LOOKBACK = 200
TREND_REVERSAL_LOOKBACK = 5
MAX_MARKET_CLOSE_QTY = 10

# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
_state = {}


def on_step(obs):
    """Called every step; return list of actions."""
    state = _state

    if not state:
        state["mid_hist"] = deque(maxlen=500)
        state["ewma_vol"] = None
        state["trade_tape"] = deque(maxlen=60)
        state["trend_dir"] = 0
        state["consecutive_trend"] = 0
        state["day_pnl"] = 0.0
        state["last_pos"] = 0
        state["day_high"] = None
        state["day_low"] = None
        state["price_hist"] = deque(maxlen=500)

    step = obs["step"]
    n_steps = obs["n_steps"]

    bid, ask = obs["best_bid"], obs["best_ask"]
    if bid is None or ask is None:
        return []

    mid = (bid + ask) // 2
    spread = ask - bid
    pos = obs["position"]
    mx = obs["limits"]["max_position"]
    rem = n_steps - step
    abspos = abs(pos)

    # ---- Track metrics ----
    state["mid_hist"].append(mid)
    state["price_hist"].append(mid)
    mid_list = list(state["mid_hist"])
    price_list = list(state["price_hist"])

    # Track day high/low
    if state["day_high"] is None or mid > state["day_high"]:
        state["day_high"] = mid
    if state["day_low"] is None or mid < state["day_low"]:
        state["day_low"] = mid
    day_high = state["day_high"]
    day_low = state["day_low"]
    day_range = day_high - day_low if day_high and day_low else 0

    # Running PnL from fills
    for fill in obs.get("fills", []):
        side = fill["side"]
        price = fill["price"]
        qty = fill["qty"]
        if side == "buy":
            state["day_pnl"] -= price * qty
        else:
            state["day_pnl"] += price * qty

    # Track recent position change (for momentum detection)
    pos_change = pos - state["last_pos"]
    state["last_pos"] = pos

    # ---- EWMA Volatility ----
    if len(mid_list) >= 2:
        chg = abs(mid_list[-1] - mid_list[-2])
        if state["ewma_vol"] is None:
            state["ewma_vol"] = chg
        else:
            state["ewma_vol"] = (1 - VOL_ALPHA) * state["ewma_vol"] + VOL_ALPHA * chg
    vol = state["ewma_vol"] if state["ewma_vol"] else 2.0

    # ---- Trade Tape ----
    for t in obs.get("trades", []):
        state["trade_tape"].append({"qty": t[1], "side": t[2]})

    # ---- Trend Detection ----
    trend = 0
    if len(mid_list) >= TREND_LOOKBACK + 1:
        lb = min(TREND_LOOKBACK, len(mid_list) - 1)
        price_move = mid_list[-1] - mid_list[-1 - lb]
        if price_move > TREND_ENTRY:
            trend = 1
        elif price_move < -TREND_ENTRY:
            trend = -1
        elif abs(price_move) <= TREND_EXIT:
            trend = 0

    if trend != 0:
        if trend == state["trend_dir"]:
            state["consecutive_trend"] += 1
        else:
            state["trend_dir"] = trend
            state["consecutive_trend"] = 1
    else:
        state["trend_dir"] = 0
        state["consecutive_trend"] = 0

    trend_dir = state["trend_dir"]
    trend_strength = abs(mid_list[-1] - mid_list[-1 - min(TREND_LOOKBACK, len(mid_list)-1)]) if len(mid_list) >= TREND_LOOKBACK+1 else 0
    is_strong_trend = trend_strength >= TREND_ENTRY_HIGH and trend_dir != 0
    in_trend_mode = (trend_dir != 0 and state["consecutive_trend"] >= 2) or is_strong_trend

    # ---- Trend Reversal Detection ----
    # If we had a strong trend but recent move is opposite, exit trend mode faster
    trend_reversal = False
    if len(mid_list) >= TREND_REVERSAL_LOOKBACK + 1:
        recent_move = mid_list[-1] - mid_list[-1 - TREND_REVERSAL_LOOKBACK]
        if trend_dir > 0 and recent_move < -TREND_ENTRY:
            trend_reversal = True
        elif trend_dir < 0 and recent_move > TREND_ENTRY:
            trend_reversal = True
    
    if trend_reversal:
        state["trend_dir"] = 0
        state["consecutive_trend"] = 0
        trend_dir = 0
        in_trend_mode = False
        is_strong_trend = False

    # ---- Order Book Imbalance ----
    bids = obs.get("bids", [])
    asks = obs.get("asks", [])
    imb = 0
    if len(bids) >= 2 and len(asks) >= 2:
        bv = sum(l[1] for l in bids[:3])
        av = sum(l[1] for l in asks[:3])
        t = bv + av
        if t > 0:
            r = bv / t
            if r > IMBALANCE_THRESH + 0.15:
                imb = 2
            elif r > IMBALANCE_THRESH:
                imb = 1
            elif r < 1 - IMBALANCE_THRESH - 0.15:
                imb = -2
            elif r < 1 - IMBALANCE_THRESH:
                imb = -1

    # ---- Trade Flow ----
    tape = list(state["trade_tape"])
    tr = 0
    if len(tape) >= TREND_WINDOW:
        recent = tape[-TREND_WINDOW:]
        bv = sum(t["qty"] for t in recent if t["side"] == "buy")
        sv = sum(t["qty"] for t in recent if t["side"] == "sell")
        t = bv + sv
        if t > 0:
            r = bv / t
            if r > 0.66:
                tr = 1
            elif r < 0.34:
                tr = -1

    # ---- Mean Reversion ----
    mr = 0
    if len(mid_list) >= MR_WINDOW:
        avg = sum(mid_list[-MR_WINDOW:]) / MR_WINDOW
        dv = mid - avg
        if dv > MR_STRONG:
            mr = -2
        elif dv > MR_ENTRY:
            mr = -1
        elif dv < -MR_STRONG:
            mr = 2
        elif dv < -MR_ENTRY:
            mr = 1

    # ---- Support/Resistance from intraday range ----
    sr_signal = 0
    if day_range > 10 and len(price_list) > 100:
        mid_of_range = (day_high + day_low) / 2
        # More nuanced: sell when near top of range, buy near bottom
        upper_thresh = mid_of_range + day_range * 0.3
        lower_thresh = mid_of_range - day_range * 0.3
        if mid > upper_thresh:
            sr_signal = -1
        elif mid < lower_thresh:
            sr_signal = 1

    # ---- Dynamic Spread ----
    hs = HALF_SPREAD_BASE
    if vol > 2.5:
        hs = min(HALF_SPREAD_BASE + int(vol * 0.5), MAX_HALF_SPREAD)
    elif vol < 1.5 and len(mid_list) > 20:
        hs = max(HALF_SPREAD_BASE - 1, MIN_HALF_SPREAD)

    if in_trend_mode:
        hs = min(hs + 2, MAX_HALF_SPREAD)

    if abspos > 15:
        hs = min(hs + abspos // 12, MAX_HALF_SPREAD)

    # ---- Inventory Skew ----
    inv_sk = round(SKEW_FACTOR * (pos / mx) * hs)
    maxsk = int(hs * MAX_SKEW_RATIO)
    inv_sk = max(-maxsk, min(maxsk, inv_sk))

    # ---- Signal Combination ----
    sig = 0
    sig -= imb * 1
    sig -= tr * 1
    sig -= mr * 1
    sig -= sr_signal * 1
    if in_trend_mode:
        sig -= trend_dir * 1

    sig = max(-2, min(2, sig))
    comb = inv_sk + sig
    comb = max(-maxsk - 2, min(maxsk + 2, comb))
    center = mid - comb

    # ---- Quote Prices ----
    bp = max(int(center) - hs, 1)
    sp = int(center) + hs

    # Trend-following adjustment
    if trend_dir > 0:
        bp = min(bp + 1, mid - 1)
        sp = sp + 1
    elif trend_dir < 0:
        bp = max(bp - 1, 1)
        sp = max(sp - 1, mid + 1)

    # Ensure quotes don't cross the spread
    if bp >= ask:
        bp = ask - 1
    if sp <= bid:
        sp = bid + 1

    # ---- Stop Loss Check ----
    stop_loss_action = False
    if abspos >= STOP_LOSS_POS:
        stop_loss_action = True
    elif abspos >= STOP_LOSS_WARN:
        if (pos > 0 and (imb <= -1 or trend_dir < 0)) or \
           (pos < 0 and (imb >= 1 or trend_dir > 0)):
            stop_loss_action = True

    # ---- Position Sizing ----
    sz = BASE_SIZE
    if spread <= 4:
        sz = min(MAX_SIZE, BASE_SIZE + 2)
    elif spread >= 12:
        sz = max(1, BASE_SIZE - 1)
    if abspos > 25:
        sz = max(1, BASE_SIZE - 1)
    if abspos > 35:
        sz = max(1, BASE_SIZE - 2)
    if stop_loss_action:
        sz = MAX_SIZE

    # Volatility scaling
    if vol < VOL_SCALE_LOW and not in_trend_mode:
        sz = min(MAX_SIZE, sz + 1)
    elif vol > VOL_SCALE_HIGH:
        sz = max(1, sz - 1)

    trend_sz = 0
    if is_strong_trend and abspos < MAX_TREND_POS:
        trend_sz = BASE_SIZE + 1

    # ---- Position-based quoting limits ----
    prevent_buy = pos >= MAX_LONG_POS_SELL_ONLY
    prevent_sell = pos <= MAX_SHORT_POS_BUY_ONLY
    stop_buy = pos >= MAX_LONG_POS_QUOTE
    stop_sell = pos <= MAX_SHORT_POS_QUOTE

    # ---- Build Actions ----
    actions = []

    if step % QUOTE_EVERY == 0:
        actions.append({"type": "cancel_all"})

        if stop_loss_action:
            # More aggressive: use larger quantities to reduce position
            if pos > 0:
                sell_sz = min(MAX_STOP_LOSS_QTY, abspos)
                if pos - sell_sz >= -mx:
                    sp_sl = max(bid - 1, 1)
                    actions.append({"type": "limit", "side": "sell", "price": max(sp_sl, 1), "qty": sell_sz})
            elif pos < 0:
                buy_sz = min(MAX_STOP_LOSS_QTY, abspos)
                if pos + buy_sz <= mx:
                    bp_sl = min(ask + 1, 99999)
                    actions.append({"type": "limit", "side": "buy", "price": min(bp_sl, 99999), "qty": buy_sz})
            else:
                if pos + sz <= mx:
                    actions.append({"type": "limit", "side": "buy", "price": bp, "qty": sz})
                if pos - sz >= -mx:
                    actions.append({"type": "limit", "side": "sell", "price": sp, "qty": sz})

        elif is_strong_trend and abspos < MAX_TREND_POS and not (stop_buy and stop_sell):
            if trend_dir > 0:
                buy_sz = trend_sz
                can_buy = not prevent_buy and not stop_buy
                if can_buy and pos + buy_sz <= mx:
                    actions.append({"type": "limit", "side": "buy", "price": bp, "qty": buy_sz})
                sell_sz = max(1, BASE_SIZE - 1)
                can_sell = not stop_sell
                if can_sell and pos - sell_sz >= -mx:
                    actions.append({"type": "limit", "side": "sell", "price": sp + 2, "qty": sell_sz})
                if pos < 0 and can_buy and pos + buy_sz + 1 <= mx:
                    actions.append({"type": "limit", "side": "buy", "price": min(bp + 1, ask - 1), "qty": BASE_SIZE})
            else:
                sell_sz = trend_sz
                can_sell = not prevent_sell and not stop_sell
                if can_sell and pos - sell_sz >= -mx:
                    actions.append({"type": "limit", "side": "sell", "price": sp, "qty": sell_sz})
                buy_sz = max(1, BASE_SIZE - 1)
                can_buy = not stop_buy
                if can_buy and pos + buy_sz <= mx:
                    actions.append({"type": "limit", "side": "buy", "price": bp - 2, "qty": buy_sz})
                if pos > 0 and can_sell and pos - sell_sz - 1 >= -mx:
                    actions.append({"type": "limit", "side": "sell", "price": max(sp - 1, bid + 1), "qty": BASE_SIZE})

        elif in_trend_mode and abspos < MAX_TREND_POS:
            if trend_dir > 0:
                can_buy = not prevent_buy and not stop_buy
                can_sell = not stop_sell
                if can_buy and pos + BASE_SIZE + 1 <= mx:
                    actions.append({"type": "limit", "side": "buy", "price": bp, "qty": BASE_SIZE + 1})
                if can_sell and pos - BASE_SIZE >= -mx:
                    actions.append({"type": "limit", "side": "sell", "price": sp + 1, "qty": BASE_SIZE})
            else:
                can_sell = not prevent_sell and not stop_sell
                can_buy = not stop_buy
                if can_sell and pos - BASE_SIZE - 1 >= -mx:
                    actions.append({"type": "limit", "side": "sell", "price": sp, "qty": BASE_SIZE + 1})
                if can_buy and pos + BASE_SIZE <= mx:
                    actions.append({"type": "limit", "side": "buy", "price": bp - 1, "qty": BASE_SIZE})
        else:
            can_buy = not stop_buy
            can_sell = not stop_sell
            if can_buy and pos + sz <= mx:
                actions.append({"type": "limit", "side": "buy", "price": bp, "qty": sz})
            if can_sell and pos - sz >= -mx:
                actions.append({"type": "limit", "side": "sell", "price": sp, "qty": sz})

    # ---- ENDGAME ----
    if rem <= ENDGAME_START and abspos > ENDGAME_TARGET:
        urgency = 1.0 + (ENDGAME_START - rem) / ENDGAME_START
        if rem <= 50:
            urgency = urgency * 1.5
        if rem <= 20:
            urgency = urgency * 2.0

        # PnL-aware urgency: if losing money, flatten harder
        if state["day_pnl"] < 0 and abspos > 10:
            urgency *= 1.3

        if step % QUOTE_EVERY == 0:
            actions = [{"type": "cancel_all"}]

            if pos > 0:
                # Use market orders earlier and more aggressively
                if rem <= ENDGAME_MARKET_CLOSE and abspos > ENDGAME_TARGET:
                    close_sz = min(MAX_MARKET_CLOSE_QTY, abspos - ENDGAME_TARGET)
                    if close_sz > 0 and pos - close_sz >= -mx:
                        actions.append({"type": "market", "side": "sell", "qty": close_sz})
                    remaining = abspos - ENDGAME_TARGET - close_sz
                    if remaining > 0:
                        sp_e = max(bid - int(hs * 0.3 * urgency), 1)
                        if pos - remaining >= -mx:
                            actions.append({"type": "limit", "side": "sell", "price": max(sp_e, 1), "qty": remaining})
                else:
                    sell_sz = min(MAX_SIZE, abspos - ENDGAME_TARGET)
                    sp_e = mid - int(hs * 0.5 * urgency)
                    if sp_e <= mid:
                        sp_e = max(bid + 1, sp_e)
                    if pos - sell_sz >= -mx:
                        actions.append({"type": "limit", "side": "sell", "price": max(sp_e, 1), "qty": sell_sz})
            else:
                if rem <= ENDGAME_MARKET_CLOSE and abspos > ENDGAME_TARGET:
                    close_sz = min(MAX_MARKET_CLOSE_QTY, abspos - ENDGAME_TARGET)
                    if close_sz > 0 and pos + close_sz <= mx:
                        actions.append({"type": "market", "side": "buy", "qty": close_sz})
                    remaining = abspos - ENDGAME_TARGET - close_sz
                    if remaining > 0:
                        bp_e = min(ask + int(hs * 0.3 * urgency), 99999)
                        if pos + remaining <= mx:
                            actions.append({"type": "limit", "side": "buy", "price": min(bp_e, 99999), "qty": remaining})
                else:
                    buy_sz = min(MAX_SIZE, abspos - ENDGAME_TARGET)
                    bp_e = mid + int(hs * 0.5 * urgency)
                    if bp_e >= mid:
                        bp_e = min(ask - 1, bp_e)
                    if pos + buy_sz <= mx:
                        actions.append({"type": "limit", "side": "buy", "price": max(bp_e, 1), "qty": buy_sz})

    # ---- Clip to max orders per step ----
    max_orders = obs["limits"]["max_orders_per_step"]
    if len(actions) > max_orders:
        actions = [actions[0]] + actions[1:max_orders]

    return actions
