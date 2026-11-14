import sys
from pathlib import Path

import pytest

from codeclash.experiments.market_social.artifacts import SnapshotStore, digest, read_json
from codeclash.experiments.market_social.protocol import Scenario
from codeclash.experiments.market_social.runner import RUNTIME, TrustedRunner, engine_hash

sys.path.insert(0, str(RUNTIME))
from market.background import FundamentalTrader, MarketState
from market.random_inputs import EventRandom
from market.simulation import TradingDay


class FixedBot:
    timeout = 0.5
    disabled = False

    def send(self, observation, step):
        self.obs = observation

    def receive(self, *args):
        obs = self.obs
        if obs["step"] % 10 or obs["best_bid"] is None or obs["best_ask"] is None:
            return []
        return [
            {"type": "cancel_all"},
            {"type": "limit", "side": "buy", "price": obs["best_bid"], "qty": 2},
            {"type": "limit", "side": "sell", "price": obs["best_ask"], "qty": 2},
        ]

    def stats(self):
        return {"decisions": 0, "timeouts": 0, "skipped_steps": 0, "errors": 0, "disabled": False, "error_samples": []}


def test_legacy_results_match_pre_change_fixtures_exactly():
    fixtures = read_json(Path(__file__).parent / "fixtures/market_legacy.json")
    params = read_json(RUNTIME / "market_params.json")
    for fixture in fixtures:
        result = TradingDay(
            {name: FixedBot() for name in fixture["bots"]}, seed=fixture["seed"], n_steps=200, market_params=params
        ).run()
        assert digest(result) == fixture["sha256"]
        assert "audit" not in result


def test_keyed_draws_are_independent_of_other_events_and_branches():
    rng = EventRandom(42, "fundamental0")
    expected = rng.at(3, "observation_noise").gauss(0, 30)
    for i in range(100):
        rng.at(i, "passive_side").random()
    assert rng.at(3, "observation_noise").gauss(0, 30) == expected
    first = FundamentalTrader("fundamental0", EventRandom(42, "fundamental0"), rate=1)
    second = FundamentalTrader("fundamental0", EventRandom(42, "fundamental0"), rate=1)
    # One candidate's market triggers the extra passive-side draw; the other's does not.
    first.decide(MarketState(0, None, None, None, 1000, [], 1000), 0, [])
    second.decide(MarketState(0, None, 1, None, 1000, [], 1000), 0, [])
    state = MarketState(1, None, None, None, 1000, [], 1000)
    assert first.decide(state, 0, []) == second.decide(state, 0, [])


def test_keyed_accounts_conserve_and_audit_does_not_change_observations():
    def run(audit):
        bot = FixedBot()
        day = TradingDay({"slot0": bot}, seed=100, n_steps=100, rng_mode="keyed_v1", audit=audit)
        return day.run(), bot.obs

    audited, observed = run(True)
    plain, original_observed = run(False)
    assert observed == original_observed
    assert {key: value for key, value in audited.items() if key != "audit"} == plain
    assert all(audited["audit"][key] == 0 for key in ("cash_ticks", "position", "pnl_ticks"))
    assert all(type(a["pnl_ticks"]) is int for a in audited["audit"]["accounts"].values())
    assert audited["trades"]


def test_local_trusted_adapter_explicit_days_cache_and_helpers(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "trader.py").write_text("from helper import on_step\n")
    (source / "helper.py").write_text("def on_step(obs): return []\n")
    store = SnapshotStore(tmp_path / "snapshots")
    first = store.capture(source)
    runner = TrustedRunner(
        store, tmp_path / "results", Scenario(steps=20), image="fixture", expected_engine=engine_hash(), local_test=True
    )
    assert runner.validate(first) == ""
    result = runner.evaluate({"A": first, "B": first}, [13, 77])
    assert [d["seed"] for d in result["days"]] == [13, 77]
    assert all(d["bots"]["A"]["pnl_ticks"] == 0 for d in result["days"])
    cached = runner.evaluate({"A": first, "B": first}, [13, 77])
    assert cached["cache_hit"] and cached["executed_days"] == 0
    assert not result["cache_hit"] and result["executed_days"] == 2
    assert cached["days"] == result["days"] and cached["cache_key"] == result["cache_key"]
    assert runner.hits == 1
    (source / "helper.py").write_text("def on_step(obs): return [{'type':'cancel_all'}]\n")
    second = store.capture(source)
    changed = runner.evaluate({"A": second, "B": first}, [13, 77])
    swapped = runner.evaluate({"A": first, "B": first}, [13, 77], slots={"A": "slot1", "B": "slot0"})
    assert len({r["cache_key"] for r in (result, changed, swapped)}) == 3
    with pytest.raises(ValueError, match="unique"):
        runner.evaluate({"A": first}, [13, 13])


@pytest.mark.parametrize(
    "code",
    [
        "def on_step(obs): return 'not a list'",
        "def on_step(obs): raise ValueError('bad')",
        "def another(obs): return []",
        "import does_not_exist\ndef on_step(obs): return []",
    ],
)
def test_invalid_candidates_are_rejected_before_scoring(tmp_path, code):
    source = tmp_path / "source"
    source.mkdir()
    (source / "trader.py").write_text(code)
    store = SnapshotStore(tmp_path / "snapshots")
    snapshot = store.capture(source)
    runner = TrustedRunner(
        store, tmp_path / "results", Scenario(steps=1), image="fixture", expected_engine=engine_hash(), local_test=True
    )
    assert runner.validate(snapshot)


def test_cooperative_total_has_optimization_space():
    class Idle(FixedBot):
        def receive(self, *args):
            return []

    params = read_json(RUNTIME / "market_params.json")
    totals = []
    for bot in (Idle, FixedBot):
        result = TradingDay(
            {"A": bot(), "B": bot()}, seed=41, n_steps=300, market_params=params, rng_mode="keyed_v1", audit=True
        ).run()
        totals.append(sum(result["audit"]["accounts"][a]["pnl_ticks"] for a in ("A", "B")))
        assert result["audit"]["pnl_ticks"] == 0
    assert totals[0] == 0 and totals[1] != 0
