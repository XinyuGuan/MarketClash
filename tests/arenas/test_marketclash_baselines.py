"""Tests for the MarketClash reference bots and evaluation tools (no Docker needed)."""

import importlib.util
import sys
from pathlib import Path

import pytest

from codeclash.arenas.marketclash.marketclash import VALIDATION_OBSERVATION

ARENA_DIR = Path(__file__).resolve().parents[2] / "codeclash" / "arenas" / "marketclash"
sys.path.insert(0, str(ARENA_DIR / "runtime"))
sys.path.insert(0, str(ARENA_DIR / "tools"))

import checkpoint  # noqa: E402
import evaluate  # noqa: E402
from market.simulation import TradingDay  # noqa: E402

BOTS = sorted((ARENA_DIR / "baselines").rglob("*.py"))


def load_bot(path: Path):
    """Fresh module per call, since bots keep module-level state."""
    spec = importlib.util.spec_from_file_location(f"bot_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class InProcessBot:
    timeout = 0.05
    disabled = False

    def __init__(self, module):
        self.module = module
        self._obs = None

    def send(self, observation, step):
        self._obs = observation

    def receive(self, deadline, step):
        return self.module.on_step(self._obs)

    def stats(self):
        return {"decisions": 0, "timeouts": 0, "skipped_steps": 0, "errors": 0, "disabled": False, "error_samples": []}


@pytest.mark.parametrize("path", BOTS, ids=lambda p: p.stem)
def test_bot_passes_arena_validation(path):
    assert isinstance(load_bot(path).on_step(dict(VALIDATION_OBSERVATION)), list)


@pytest.mark.parametrize("path", [p for p in BOTS if p.stem != "spammer"], ids=lambda p: p.stem)
def test_bot_trades_a_day_without_rejections(path):
    result = TradingDay({"bot": InProcessBot(load_bot(path))}, seed=1_000_000, n_steps=300).run()["bots"]["bot"]

    assert result["rejected"] == 0, result["reject_samples"]
    if path.stem == "noop":
        assert result["pnl"] == 0 and result["orders"] == 0
    else:
        assert result["orders"] > 0


class TestStatistics:
    def test_estimate_of_constant_series(self):
        est = evaluate.estimate([2.0] * 10)

        assert (est.mean, est.low, est.high, est.sd) == (2.0, 2.0, 2.0, 0.0)
        assert est.significant

    def test_bootstrap_is_seeded_and_brackets_the_mean(self):
        values = [float(v) for v in range(-20, 31)]

        assert evaluate.bootstrap_ci(values) == evaluate.bootstrap_ci(values)
        low, high = evaluate.bootstrap_ci(values)
        assert low < 5.0 < high

    def test_paired_difference(self):
        est = evaluate.paired([3.0, 5.0, 7.0], [1.0, 3.0, 5.0])

        assert est.mean == 2.0 and est.sd == 0.0

    def test_days_needed(self):
        assert evaluate.days_needed(sd=10.0, effect=1.0) == 385

    def test_spearman(self):
        order = ["a", "b", "c", "d"]

        assert checkpoint._spearman(order, order) == 1.0
        assert checkpoint._spearman(order, order[::-1]) == -1.0
