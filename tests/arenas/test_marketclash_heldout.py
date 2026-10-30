"""Tests for MarketClash's held-out families (tools/heldout_markets.py, tools/rankings.py)."""

import json
import random
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[2] / "codeclash" / "arenas" / "marketclash" / "tools"
sys.path.insert(0, str(TOOLS_DIR))

import heldout_markets  # noqa: E402
import rankings  # noqa: E402


def _stream(kappa: float, n: int) -> list[dict]:
    rng = random.Random(heldout_markets.GENERATOR_SEED)
    return [heldout_markets.draw(rng, kappa=kappa) for _ in range(n)]


def test_v1_family_shares_every_draw_but_the_reversion():
    v2, v1 = _stream(heldout_markets.FAMILIES["v2"]["kappa"], 36), _stream(heldout_markets.FAMILIES["v1"]["kappa"], 36)

    for a, b in zip(v2, v1, strict=True):
        assert a["market_params"]["fundamental"].pop("kappa") == 0.0
        assert b["market_params"]["fundamental"].pop("kappa") == 0.005
        assert a == b


def test_v2_family_stream_is_unchanged():
    # Each accepted configuration of H is its candidate's draw plus the fitted dealer parameters.
    draws = _stream(0.0, 36)
    for path in sorted((heldout_markets.ARENA_DIR / "markets" / "heldout").glob("candidate_*.json")):
        config = json.loads(path.read_text())
        drawn = draws[int(path.stem.split("_")[1])]
        assert config["background"] == drawn["background"]
        assert config["market_params"]["fundamental"] == drawn["market_params"]["fundamental"]
        fitted_mm = config["market_params"]["traders"]["mm"]
        assert {k: v for k, v in fitted_mm.items() if k not in ("belief_impact", "flow_persistence")} == (
            drawn["market_params"]["traders"]["mm"]
        )


def test_a_family_name_selects_only_its_own_configurations():
    selected = rankings.select_markets(["held-out"])

    assert len(selected) == 13
    assert all(m.startswith("held-out ") for m in selected)
