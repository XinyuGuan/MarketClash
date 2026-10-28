"""Tests for the profit attribution of MarketClash's evaluation tools."""

import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[2] / "codeclash" / "arenas" / "marketclash" / "tools"
sys.path.insert(0, str(TOOLS_DIR))

from attribution import attribute  # noqa: E402


def test_parts_split_one_fill():
    # Bought 1 at 100 when the step started at a mid of 101, the value was 103, and the close marks 106.
    prices = [[100, 102, None], [100, 102, None]]
    parts = attribute(prices, [103.0, 103.0], [[1, "buy", 100, 1]], mark=106)

    assert parts == {"spread": 0.01, "value": 0.02, "holding": 0.03}


def test_parts_sum_to_pnl():
    prices = [[99, 101, None], [104, 106, None], [96, 98, None], [101, 103, None]]
    fundamental = [100.0, 104.5, 98.0, 101.0]
    fills = [[1, "buy", 101, 3], [2, "sell", 104, 2], [3, "sell", 96, 4]]
    mark = 102

    parts = attribute(prices, fundamental, fills, mark)

    cash = -101 * 3 + 104 * 2 + 96 * 4
    position = 3 - 2 - 4
    assert round(sum(parts.values()), 4) == round((cash + position * mark) / 100, 4)
