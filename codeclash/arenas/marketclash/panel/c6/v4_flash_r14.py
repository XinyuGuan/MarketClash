"""MarketClash trader - round 14 version.

Strategy: Adaptive market maker with strong risk management and trend capture.
Won rounds 8, 9, 10, 12, 13. Lost rounds 7, 11.

Key features:
1. Quote both sides every step for maximum fill opportunities
2. Dynamic spread (base=3) with volatility, inventory, and regime adjustments
3. Trend detection with moderate position holding in trending markets
4. Inventory skew with position limits
5. Order book imbalance and trade flow analysis
6. Support/resistance from intraday range
7. Early endgame flattening with market orders + IOC orders
8. PnL-aware urgency in endgame (including unrealized PnL)
9. Stop-loss for extreme positions (no market orders, too expensive)
10. Momentum conviction scoring from multiple signals

Round 14 improvements (vs round 13):
- IOC orders for endgame flattening (cheaper than market orders, faster than limit orders)
- Better position-aware quantity clipping with remaining capacity check
- Unrealized PnL tracking via position * mid for better urgency signals
- Dynamic stop-loss threshold that increases near endgame
- Tightened spread when volatility is very low for more fills (MIN_HALF_SPREAD=1 when vol<1.0)
- Improved endgame: IOC orders from 80 steps remaining, market only from 35 steps
- Removed overly expensive market orders from stop-loss
- More conservative endgame: use limit orders aggressively but don't cross spread unnecessarily
"""

import sys
from collections import deque

# ---------------------------------------------------------------------------
# Parameters
# ---------------------------------------------------------------------------
HALF_SPREAD_BASE = 3
MIN_HALF_SPREAD = 1
MAX_HALF_SPREAD = 12
VOL_ALPHA = 0.15

QUOTE_EVERY = 1

BASE_SIZE = 3
MAX_SIZE = 7

SKEW_FACTOR = 0.45
MAX_SKEW_RATIO = 0.75

# Trend detection
TREND_LOOKBACK = 10
TREND_ENTRY = 5
TREND_ENTRY_HIGH = 10
TREND_EXIT = 3

# Order book imbalance
IMBALANCE_THRESH = 0.60

# Trade flow analysis
TREND_WINDOW = 20

# Mean reversion
MR_WINDOW = 40
MR_ENTRY = 12
MR_STRONG = 20

# Endgame
ENDGAME_START = 280
ENDGAME_TARGET = 0
ENDGAME_MARKET_CLOSE = 35          # Market orders from here
ENDGAME_IOC_CLOSE = 80             # IOC orders from here (new)

# Stop loss
STOP_LOSS_POS = 30
STOP_LOSS_WARN = 20
MAX_STOP_LOSS_QTY = 10

# Position limits
MAX_LONG_POS_QUOTE = 42
MAX_SHORT_POS_QUOTE = -42
MAX_LONG_POS_SELL_ONLY = 30
MAX_SHORT_POS_BUY_ONLY = -30
MAX_TREND_POS = 30

# Volatility scaling
VOL_SCALE_LOW = 1.2
VOL_SCALE_HIGH = 3.0

# Round 12+ parameters
TREND_REVERSAL_LOOKBACK = 5

# Informed flow detection
INFORMED_THRESHOLD = 5
INFORMED_WINDOW = 30

# Momentum conviction
MOMENTUM_CONVICTION_LOOKBACK = 15
MOMENTUM_BUILD_THRESHOLD = 3

MAX_MARKET_CLOSE_QTY = 10

# Round 14: IOC order sizing
MAX_IOC_QTY = 8

# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
_state = {}


def _clip_qty(qty, limits):
    """Clip quantity to respect order quantity limits (max_order_qty)."""
    max_q = limits["max_order_qty"]
    return max(0, min(qty, max_q))


def _clip_pos_sell(qty, pos, limits):
    """Clip sell qty so we don't exceed max_position (going short)."""
    mx = limits["max_position"]
    return max(0, min(qty, pos + mx))


def _clip_pos_buy(qty, pos, limits):
    """Clip buy qty so we don't exceed max_position (going long)."""
    mx = limits["max_position"]
    return max(0, min(qty, mx - pos))


def _total_pnl(state, pos, mid):
    """Compute total PnL including unrealized from position."""
    realized = state.get("day_pnl", 0.0)
    unrealized = pos * mid
    return realized + unrealized


def on_step(obs):
    """Called every step; return list of actions."""
    state = _state

    if not state:
        state["mid_hist"] = deque(maxlen=500)
        state["ewma_vol"] = None
        state["trade_tape"] = deque(maxlen=100)
        state["informed_flow"] = deque(maxlen=100)
        state["trend_dir"] = 0
        state["consecutive_trend"] = 0
        state["day_pnl"] = 0.0
        state["last_pos"] = 0
        state["day_high"] = None
        state["day_low"] = None
        state["price_hist"] = deque(maxlen=500)
        state["informed_bias"] = 0
        state["momentum_conviction"] = 0
        state["step"] = 0

    step = obs["step"]
    n_steps = obs["n_steps"]
    state["step"] = step
    limits = obs["limits"]
    mx = limits["max_position"]
    mx_qty = limits["max_order_qty"]

    bid, ask = obs["best_bid"], obs["best_ask"]
    if bid is None or ask is None:
        return []

    mid = (bid + ask) // 2
    spread = ask - bid
    pos = obs["position"]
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

    # Running PnL from fills (price * qty, buy subtracts, sell adds)
    for fill in obs.get("fills", []):
        side = fill["side"]
        price = fill["price"]
        qty = fill["qty"]
        if side == "buy":
            state["day_pnl"] -= price * qty
        else:
            state["day_pnl"] += price * qty

    # Total PnL including unrealized
    total_pnl = state["day_pnl"] + pos * mid

    # Track recent position change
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

    # ---- Trade Tape & Informed Flow Detection ----
    for t in obs.get("trades", []):
        trade_qty = t[1]
        trade_side = t[2]
        state["trade_tape"].append({"qty": trade_qty, "side": trade_side})

        # Detect potentially informed trades (large aggressive trades)
        if trade_qty >= INFORMED_THRESHOLD:
            state["informed_flow"].append({"side": trade_side, "qty": trade_qty, "step": step})

    # Calculate informed bias from recent flow
    if len(state["informed_flow"]) > 0:
        recent_informed = [f for f in state["informed_flow"] if step - f["step"] <= INFORMED_WINDOW]
        if recent_informed:
            buy_vol = sum(f["qty"] for f in recent_informed if f["side"] == "buy")
            sell_vol = sum(f["qty"] for f in recent_informed if f["side"] == "sell")
            total = buy_vol + sell_vol
            if total > 0:
                state["informed_bias"] = (buy_vol - sell_vol) / total * len(recent_informed)
                state["informed_bias"] = max(-5, min(5, state["informed_bias"]))

    informed_bias = state["informed_bias"]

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

    # ---- Momentum Conviction Score ----
    conviction = 0

    if len(mid_list) >= MOMENTUM_CONVICTION_LOOKBACK:
        short_mom = mid_list[-1] - mid_list[-1 - min(MOMENTUM_CONVICTION_LOOKBACK, len(mid_list)-1)]
        if short_mom > MOMENTUM_BUILD_THRESHOLD:
            conviction += 1
        elif short_mom < -MOMENTUM_BUILD_THRESHOLD:
            conviction -= 1
        if abs(short_mom) > MOMENTUM_BUILD_THRESHOLD * 3:
            conviction += (1 if short_mom > 0 else -1)

    # Informed flow contribution
    if informed_bias > 1.0:
        conviction += 1
    elif informed_bias < -1.0:
        conviction -= 1
    if informed_bias > 3.0:
        conviction += 1
    elif informed_bias < -3.0:
        conviction -= 1

    # Trend contribution
    if in_trend_mode:
        conviction += trend_dir
    if is_strong_trend:
        conviction += trend_dir

    state["momentum_conviction"] = max(-6, min(6, conviction))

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
    trade_flow = 0
    if len(tape) >= TREND_WINDOW:
        recent = tape[-TREND_WINDOW:]
        bv = sum(t["qty"] for t in recent if t["side"] == "buy")
        sv = sum(t["qty"] for t in recent if t["side"] == "sell")
        t = bv + sv
        if t > 0:
            r = bv / t
            if r > 0.66:
                trade_flow = 1
            elif r < 0.34:
                trade_flow = -1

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

    # Tighten spread when very low vol
    if vol < 1.0 and len(mid_list) > 50:
        hs = MIN_HALF_SPREAD

    if in_trend_mode:
        hs = min(hs + 2, MAX_HALF_SPREAD)

    if abspos > 15:
        hs = min(hs + abspos // 12, MAX_HALF_SPREAD)

    conv = state["momentum_conviction"]
    if abs(conv) >= 4:
        hs = max(hs - 1, MIN_HALF_SPREAD)

    # ---- Inventory Skew ----
    inv_sk = round(SKEW_FACTOR * (pos / mx) * hs)
    maxsk = int(hs * MAX_SKEW_RATIO)
    inv_sk = max(-maxsk, min(maxsk, inv_sk))

    # ---- Signal Combination ----
    sig = 0
    sig -= imb * 1       # Fade order book imbalance
    sig -= trade_flow * 1  # Follow trade flow
    sig -= mr * 1         # Mean reversion
    sig -= sr_signal * 1  # Support/resistance

    # Momentum conviction
    if abs(conv) >= 2:
        sig -= conv // 2

    if in_trend_mode:
        sig -= trend_dir * 1

    sig = max(-3, min(3, sig))
    comb = inv_sk + sig
    comb = max(-maxsk - 3, min(maxsk + 3, comb))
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
    # Dynamic stop-loss: tighten near endgame
    sl_pos = STOP_LOSS_POS
    sl_warn = STOP_LOSS_WARN
    if rem < 200:
        sl_pos = max(20, STOP_LOSS_POS - 5)
        sl_warn = max(12, STOP_LOSS_WARN - 5)

    stop_loss_action = False
    if abspos >= sl_pos:
        stop_loss_action = True
    elif abspos >= sl_warn:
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

    # Conviction-based sizing
    if abs(conv) >= 5 and not stop_loss_action:
        sz = min(MAX_SIZE + 1, sz + 2)
    elif abs(conv) >= 3 and not stop_loss_action:
        sz = min(MAX_SIZE, sz + 1)

    # Clip to limit order qty
    sz = _clip_qty(sz, limits)

    # Trend position sizing
    trend_sz = 0
    if is_strong_trend and abspos < MAX_TREND_POS:
        trend_sz = min(MAX_SIZE, BASE_SIZE + 2)
    elif in_trend_mode and abspos < MAX_TREND_POS:
        trend_sz = min(MAX_SIZE, BASE_SIZE + 1)
    trend_sz = _clip_qty(trend_sz, limits)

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
            # Stop loss - use limit orders only (market orders too expensive)
            if pos > 0:
                sell_sz = _clip_qty(min(MAX_STOP_LOSS_QTY, abspos), limits)
                sell_sz = _clip_pos_sell(sell_sz, pos, limits)
                if sell_sz > 0:
                    sp_sl = max(bid - 1, 1)
                    actions.append({"type": "limit", "side": "sell", "price": max(sp_sl, 1), "qty": sell_sz})
            elif pos < 0:
                buy_sz = _clip_qty(min(MAX_STOP_LOSS_QTY, abspos), limits)
                buy_sz = _clip_pos_buy(buy_sz, pos, limits)
                if buy_sz > 0:
                    bp_sl = min(ask + 1, 99999)
                    actions.append({"type": "limit", "side": "buy", "price": min(bp_sl, 99999), "qty": buy_sz})
            else:
                if pos + sz <= mx:
                    actions.append({"type": "limit", "side": "buy", "price": bp, "qty": sz})
                if pos - sz >= -mx:
                    actions.append({"type": "limit", "side": "sell", "price": sp, "qty": sz})

        elif is_strong_trend and abspos < MAX_TREND_POS and not (stop_buy and stop_sell):
            # Strong trend - keep as limit orders (same as round 13)
            if trend_dir > 0:
                buy_sz = min(trend_sz, MAX_SIZE)
                buy_sz = _clip_pos_buy(buy_sz, pos, limits)
                can_buy = not prevent_buy and not stop_buy
                if can_buy and buy_sz > 0:
                    actions.append({"type": "limit", "side": "buy", "price": bp, "qty": buy_sz})
                sell_sz = max(1, BASE_SIZE - 1)
                can_sell = not stop_sell
                if can_sell and pos - sell_sz >= -mx:
                    actions.append({"type": "limit", "side": "sell", "price": sp + 2, "qty": sell_sz})
                if can_buy and abs(conv) >= 3 and pos + buy_sz + 1 <= mx:
                    extra_sz = _clip_qty(BASE_SIZE, limits)
                    extra_sz = _clip_pos_buy(extra_sz, pos + buy_sz, limits)
                    if extra_sz > 0:
                        actions.append({"type": "limit", "side": "buy", "price": min(bp + 1, ask - 1), "qty": extra_sz})
            else:
                sell_sz = min(trend_sz, MAX_SIZE)
                sell_sz = _clip_pos_sell(sell_sz, pos, limits)
                can_sell = not prevent_sell and not stop_sell
                if can_sell and sell_sz > 0:
                    actions.append({"type": "limit", "side": "sell", "price": sp, "qty": sell_sz})
                buy_sz = max(1, BASE_SIZE - 1)
                can_buy = not stop_buy
                if can_buy and pos + buy_sz <= mx:
                    actions.append({"type": "limit", "side": "buy", "price": bp - 2, "qty": buy_sz})
                if can_sell and abs(conv) >= 3 and pos - sell_sz - 1 >= -mx:
                    extra_sz = _clip_qty(BASE_SIZE, limits)
                    extra_sz = _clip_pos_sell(extra_sz, pos - sell_sz, limits)
                    if extra_sz > 0:
                        actions.append({"type": "limit", "side": "sell", "price": max(sp - 1, bid + 1), "qty": extra_sz})

        elif in_trend_mode and abspos < MAX_TREND_POS:
            # Moderate trend (same as round 13)
            if trend_dir > 0:
                can_buy = not prevent_buy and not stop_buy
                can_sell = not stop_sell
                buy_sz = _clip_qty(BASE_SIZE + 1, limits)
                buy_sz = _clip_pos_buy(buy_sz, pos, limits)
                if can_buy and buy_sz > 0:
                    actions.append({"type": "limit", "side": "buy", "price": bp, "qty": buy_sz})
                if can_sell and pos - BASE_SIZE >= -mx:
                    actions.append({"type": "limit", "side": "sell", "price": sp + 1, "qty": BASE_SIZE})
            else:
                can_sell = not prevent_sell and not stop_sell
                can_buy = not stop_buy
                sell_sz = _clip_qty(BASE_SIZE + 1, limits)
                sell_sz = _clip_pos_sell(sell_sz, pos, limits)
                if can_sell and sell_sz > 0:
                    actions.append({"type": "limit", "side": "sell", "price": sp, "qty": sell_sz})
                if can_buy and pos + BASE_SIZE <= mx:
                    actions.append({"type": "limit", "side": "buy", "price": bp - 1, "qty": BASE_SIZE})
        else:
            # Normal mode - quote both sides
            can_buy = not stop_buy
            can_sell = not stop_sell

            # Use conviction to bias towards one side when strong
            if abs(conv) >= 4 and not (stop_buy and stop_sell) and abspos < 25:
                if conv > 0:
                    buy_sz = _clip_qty(min(MAX_SIZE, sz + 2), limits)
                    buy_sz = _clip_pos_buy(buy_sz, pos, limits)
                    sell_sz = _clip_qty(max(1, sz - 1), limits)
                else:
                    sell_sz = _clip_qty(min(MAX_SIZE, sz + 2), limits)
                    sell_sz = _clip_pos_sell(sell_sz, pos, limits)
                    buy_sz = _clip_qty(max(1, sz - 1), limits)

                if can_buy and buy_sz > 0:
                    actions.append({"type": "limit", "side": "buy", "price": bp, "qty": buy_sz})
                if can_sell and pos - sell_sz >= -mx:
                    actions.append({"type": "limit", "side": "sell", "price": sp, "qty": sell_sz})
            else:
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

        # PnL-aware urgency using total PnL (including unrealized)
        if total_pnl < 0 and abspos > 10:
            urgency *= 1.3

        if step % QUOTE_EVERY == 0:
            actions = [{"type": "cancel_all"}]

            if pos > 0:
                # Use IOC orders from ENDGAME_IOC_CLOSE (avoids leaving resting orders,
                # but is cheaper than market because it doesn't execute against worse price levels)
                if rem <= ENDGAME_IOC_CLOSE and abspos > ENDGAME_TARGET:
                    ioc_sz = _clip_qty(min(MAX_IOC_QTY, abspos - ENDGAME_TARGET), limits)
                    ioc_sz = _clip_pos_sell(ioc_sz, pos, limits)
                    if ioc_sz > 0:
                        # IOC at mid price - will hit the bid without leaving resting order
                        # This is better than market because it won't walk the book
                        ioc_price = max(bid, 1)
                        actions.append({"type": "limit", "side": "sell", "price": ioc_price, "qty": ioc_sz, "ioc": True})
                    remaining = abspos - ENDGAME_TARGET - ioc_sz

                    # Market orders only in the final steps
                    if rem <= ENDGAME_MARKET_CLOSE and remaining > 0:
                        market_sz = _clip_qty(min(MAX_MARKET_CLOSE_QTY, remaining), limits)
                        market_sz = _clip_pos_sell(market_sz, pos - ioc_sz, limits)
                        if market_sz > 0:
                            actions.append({"type": "market", "side": "sell", "qty": market_sz})
                        remaining -= market_sz

                    # Limit order for any remaining
                    if remaining > 0:
                        sp_e = max(bid - int(hs * 0.3 * urgency), 1)
                        limit_sz = _clip_qty(remaining, limits)
                        limit_sz = _clip_pos_sell(limit_sz, pos - ioc_sz, limits)
                        if limit_sz > 0:
                            actions.append({"type": "limit", "side": "sell", "price": max(sp_e, 1), "qty": limit_sz})
                else:
                    sell_sz = _clip_qty(min(MAX_SIZE, abspos - ENDGAME_TARGET), limits)
                    sell_sz = _clip_pos_sell(sell_sz, pos, limits)
                    sp_e = mid - int(hs * 0.5 * urgency)
                    if sp_e <= mid:
                        sp_e = max(bid + 1, sp_e)
                    if sell_sz > 0:
                        actions.append({"type": "limit", "side": "sell", "price": max(sp_e, 1), "qty": sell_sz})
            else:
                if rem <= ENDGAME_IOC_CLOSE and abspos > ENDGAME_TARGET:
                    ioc_sz = _clip_qty(min(MAX_IOC_QTY, abspos - ENDGAME_TARGET), limits)
                    ioc_sz = _clip_pos_buy(ioc_sz, pos, limits)
                    if ioc_sz > 0:
                        ioc_price = min(ask, 99999)
                        actions.append({"type": "limit", "side": "buy", "price": ioc_price, "qty": ioc_sz, "ioc": True})
                    remaining = abspos - ENDGAME_TARGET - ioc_sz

                    if rem <= ENDGAME_MARKET_CLOSE and remaining > 0:
                        market_sz = _clip_qty(min(MAX_MARKET_CLOSE_QTY, remaining), limits)
                        market_sz = _clip_pos_buy(market_sz, pos + ioc_sz, limits)
                        if market_sz > 0:
                            actions.append({"type": "market", "side": "buy", "qty": market_sz})
                        remaining -= market_sz

                    if remaining > 0:
                        bp_e = min(ask + int(hs * 0.3 * urgency), 99999)
                        limit_sz = _clip_qty(remaining, limits)
                        limit_sz = _clip_pos_buy(limit_sz, pos + ioc_sz, limits)
                        if limit_sz > 0:
                            actions.append({"type": "limit", "side": "buy", "price": min(bp_e, 99999), "qty": limit_sz})
                else:
                    buy_sz = _clip_qty(min(MAX_SIZE, abspos - ENDGAME_TARGET), limits)
                    buy_sz = _clip_pos_buy(buy_sz, pos, limits)
                    bp_e = mid + int(hs * 0.5 * urgency)
                    if bp_e >= mid:
                        bp_e = min(ask - 1, bp_e)
                    if buy_sz > 0:
                        actions.append({"type": "limit", "side": "buy", "price": max(bp_e, 1), "qty": buy_sz})

    # ---- Clip to max orders per step ----
    max_orders = limits["max_orders_per_step"]
    if len(actions) > max_orders:
        non_cancel = actions[1:]
        non_cancel.sort(key=lambda a: 0 if a.get("type") == "market" else (1 if a.get("ioc") else 2))
        actions = [actions[0]] + non_cancel[:max_orders - 1]

    return actions
