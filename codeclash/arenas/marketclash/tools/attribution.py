"""Profit attribution against the known fundamental.

A bot's daily PnL, with inventory marked at the closing fundamental, is the sum over its fills of
s * q * (F_T - p), where s is +1 for a buy and -1 for a sell, q the quantity, p the price and F_T the
closing mark. Each term splits exactly into three parts:

- spread:  s * q * (m - p)      the price against the mid at the start of the step (liquidity provision);
- value:   s * q * (F_t - m)    the mid's mispricing against the fundamental at the time (information);
- holding: s * q * (F_T - F_t)  what the value did between the fill and the close.

In a market whose fundamental is a martingale (v2) the holding part has mean zero for a trader who
does not know the future; in v1 the fundamental's reversion makes it predictable. Parts are in
dollars, and they sum to the day's PnL.
"""


def _mid(entry, fallback):
    bid, ask = entry[0], entry[1]
    return (bid + ask) / 2 if bid is not None and ask is not None else fallback


def attribute(prices: list, fundamental: list[float], fills: list, mark: int) -> dict[str, float]:
    """`prices`: [bid, ask, last] at the end of each step; `fundamental`: its value during each step;
    `fills`: [step, side, price, qty]; `mark`: the closing mark in ticks."""
    mids, last = [], fundamental[0]
    for entry in prices:
        last = _mid(entry, last)
        mids.append(last)
    parts = {"spread": 0.0, "value": 0.0, "holding": 0.0}
    for step, side, price, qty in fills:
        sign = 1 if side == "buy" else -1
        mid = mids[step - 1] if step > 0 else fundamental[0]  # the snapshot the step started from
        value = fundamental[step]
        parts["spread"] += sign * qty * (mid - price)
        parts["value"] += sign * qty * (value - mid)
        parts["holding"] += sign * qty * (mark - value)
    return {k: round(v / 100.0, 4) for k, v in parts.items()}
