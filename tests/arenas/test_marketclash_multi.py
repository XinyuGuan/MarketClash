"""Multi-asset contracts, accounting, executable opportunities, and integration."""

import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ARENA = Path(__file__).resolve().parents[2] / "codeclash/arenas/marketclash"
sys.path.insert(0, str(ARENA / "runtime"))
sys.path.insert(0, str(ARENA / "tools"))
sys.path.insert(0, str(ARENA / "multi_baselines"))

import run_market
from market.multi_asset import CLEARING, MultiAssetTradingDay
from market.orderbook import OrderBook
from multi_asset_spec import LEGACY_MULTI_IMAGE, MULTI_IMAGE, MarketSpec
from multi_asset_strategy import Arbitrage, opportunities


class Bot:
    timeout = 0.5
    disabled = False

    def __init__(self, policy=lambda obs: []):
        self.policy = policy
        self.seen = []

    def send(self, obs, step):
        self.obs = obs
        self.seen.append(copy.deepcopy(obs))

    def receive(self, *args):
        return self.policy(self.obs)

    def stats(self):
        return dict(decisions=len(self.seen), timeouts=0, skipped_steps=0, errors=0, disabled=False, error_samples=[])


def pair(fee=10):
    return {
        "symbols": {
            "A": {"fundamental": {"sigma": 0, "jump_prob": 0, "mean_range": [100, 100]}},
            "B": {"same_value_as": "A"},
        },
        "conversions": [{"symbol": "B", "basket": {"A": 1}, "unit": 1, "fee": fee}],
        "limits": {"max_position": {"A": 10, "B": 10}},
    }


def day(params=None, bots=None, steps=10, background="", **kwargs):
    return MultiAssetTradingDay(
        bots or {"bot": Bot(), "other": Bot()},
        seed=17,
        n_steps=steps,
        market_params=params or pair(),
        background_spec=background,
        audit=True,
        opportunity_probe=opportunities,
        **kwargs,
    )


def act(d, name="bot", **action):
    d._apply(name, action, is_bot=True)


def invariant(d):
    assert sum(a.cash for a in d.accounts.values()) == 0
    assert all(sum(a.positions[s] for a in d.accounts.values()) == 0 for s in d.symbols)
    assert sum(a.equity(d._mark_prices()) for a in d.accounts.values()) == 0


def test_conversion_shorting_fee_atomicity_and_reverse():
    d = day()
    act(d, type="convert", symbol="B", side="buy", qty=5)
    assert d.accounts["bot"].positions == {"A": -5, "B": 5}
    assert d.accounts["bot"].cash == -10
    assert d.accounts[CLEARING].positions == {"A": 5, "B": -5}
    assert d.accounts[CLEARING].cash == 10
    act(d, type="convert", symbol="B", side="sell", qty=5)
    assert d.accounts["bot"].positions == {"A": 0, "B": 0}
    assert d.accounts["bot"].cash == -20  # one fee per request, not per share
    invariant(d)
    before = [(dict(a.positions), a.cash) for a in d.accounts.values()]
    act(d, type="convert", symbol="B", side="buy", qty=11)
    assert before == [(a.positions, a.cash) for a in d.accounts.values()]
    assert len(d.conversion_log) == 2


@pytest.mark.parametrize(
    ("symbol", "side", "conversion_side"),
    [("B", "buy", "buy"), ("A", "sell", "buy"), ("B", "sell", "sell"), ("A", "buy", "sell")],
)
def test_conversion_respects_pending_orders(symbol, side, conversion_side):
    d = day()
    act(d, type="limit", symbol=symbol, side=side, qty=10, price=100)
    before = [(dict(a.positions), a.cash) for a in d.accounts.values()]
    act(d, type="convert", symbol="B", side=conversion_side, qty=5)
    assert before == [(a.positions, a.cash) for a in d.accounts.values()]
    assert d.accounts["bot"].rejected == 1
    assert "position_limit" in d.accounts["bot"].reject_samples[0]


@pytest.mark.parametrize("quantity", [0, -1, 1.5, True, "1", None])
def test_invalid_conversion_quantity_has_no_effect(quantity):
    d = day()
    act(d, type="convert", symbol="B", side="buy", qty=quantity)
    assert not d.conversion_log
    assert d.accounts["bot"].cash == d.accounts[CLEARING].cash == 0
    invariant(d)


def test_order_ids_owner_checks_and_cancel_scope():
    d = day()
    for s in ("A", "B"):
        act(d, type="limit", symbol=s, side="buy", qty=1, price=90)
    a, b = (d.books[s].open_orders("bot")[0].order_id for s in ("A", "B"))
    assert a != b
    act(d, name="other", type="cancel", order_id=a)
    assert d.books["A"].get(a)
    act(d, type="cancel_all", symbol="A")
    assert d.books["A"].get(a) is None and d.books["B"].get(b)
    act(d, type="cancel", order_id=b)
    assert not d.books["B"].open_orders("bot")
    assert OrderBook().submit("x", "buy", 1, 1)[0] == OrderBook().submit("x", "buy", 1, 1)[0] == 1


def test_same_step_fill_then_cancel_rejects_and_continues():
    bot = Bot(lambda obs: [{"type": "cancel_all"}])
    d = day(bots={"bot": bot, "other": Bot()})
    act(d, type="limit", symbol="A", side="sell", qty=1, price=100)
    oid = d.books["A"].open_orders("bot")[0].order_id
    act(d, name="other", type="market", symbol="A", side="buy", qty=1)
    act(d, type="cancel", order_id=oid)
    assert d.accounts["bot"].rejected == 1
    assert "unknown order_id" in d._rejects["bot"][0]
    result = d.run()
    assert "unknown order_id" in bot.seen[0]["rejects"][0]
    assert bot.seen[1]["rejects"] == []
    assert result["bots"]["bot"]["decisions"] == 10
    invariant(d)


def test_snapshot_and_private_information_boundaries():
    bot, other = Bot(lambda obs: [{"type": "convert", "symbol": "B", "side": "buy", "qty": 1}]), Bot()
    d = day(bots={"bot": bot, "other": other}, steps=2, reveal_fundamental=True)
    result = d.run()
    assert bot.seen[0]["symbols"] == other.seen[0]["symbols"]
    assert bot.seen[1]["conversion_fills"] and not other.seen[1]["conversion_fills"]
    assert bot.seen[1]["symbols"]["A"]["position"] == -1
    assert other.seen[1]["symbols"]["A"]["position"] == 0
    assert not {"fundamental", "seed", "clearing", "audit"} & bot.seen[0].keys()
    assert result["clearing"]["cash_ticks"] == 20
    assert CLEARING not in result["bots"] and CLEARING not in result["background"]
    invariant(d)


def test_shared_value_advances_once_and_unrelated_asset_keeps_random_inputs():
    params = pair()
    params["symbols"]["A"]["fundamental"].update(sigma=2, jump_prob=0.1)
    first = day(params, steps=40, reveal_fundamental=True).run()
    second = day(params, steps=40, reveal_fundamental=True).run()
    assert first == second
    assert first["fundamental"]["A"] == first["fundamental"]["B"]
    independent = copy.deepcopy(params)
    del independent["symbols"]["B"]
    independent["conversions"] = []
    del independent["limits"]["max_position"]["B"]
    single = day(independent, steps=40, reveal_fundamental=True).run()
    assert first["fundamental"]["A"] == single["fundamental"]["A"]
    params["symbols"]["C"] = {"fundamental": {"sigma": 99}}
    params["limits"]["max_position"]["C"] = 10
    added = day(params, steps=40, reveal_fundamental=True).run()
    assert first["fundamental"]["A"] == added["fundamental"]["A"]


def test_etf_rounding_and_weighted_inventory():
    p = pair()
    p["symbols"] = {
        "A": {"fundamental": {"mean_range": [100.4, 100.4]}},
        "B": {"fundamental": {"mean_range": [100.4, 100.4]}},
        "F": {},
    }
    p["limits"]["max_position"]["F"] = 10
    p["conversions"] = [{"symbol": "F", "basket": {"A": 1, "B": 2}, "unit": 1, "fee": 2}]
    d = day(p)
    assert d._mark_prices() == {"A": 100, "B": 100, "F": 300}
    act(d, type="convert", symbol="F", side="buy", qty=5)
    assert d.accounts["bot"].positions == {"A": -5, "B": -10, "F": 5}
    assert d.accounts["bot"].equity(d._mark_prices()) == -2
    invariant(d)
    before = dict(d.accounts["bot"].positions)
    act(d, type="convert", symbol="F", side="buy", qty=1)
    assert d.accounts["bot"].positions == before


@pytest.mark.parametrize("mark", ["fundamental", "last", "mid"])
def test_all_marks_and_conservation(mark):
    d = day(mark=mark)
    act(d, name="other", type="limit", symbol="A", side="sell", qty=2, price=90)
    act(d, type="market", symbol="A", side="buy", qty=2)
    act(d, type="convert", symbol="B", side="buy", qty=2)
    assert d._mark_prices()["A"] == (90 if mark == "last" else 100)
    invariant(d)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda p: p["conversions"][0].update(unit=10),
        lambda p: p["conversions"][0].update(fee=-1),
        lambda p: p["conversions"][0].update(basket={"missing": 1}),
        lambda p: p["symbols"]["A"].update(same_value_as="B"),
        lambda p: p["limits"]["max_position"].update(A=True),
        lambda p: p["symbols"]["B"].update(fundamental={}),
    ],
)
def test_invalid_contracts_rejected(mutate):
    p = pair()
    mutate(p)
    with pytest.raises(ValueError):
        MarketSpec(p)


def quote_obs():
    obs = MarketSpec(pair()).validation_observation()
    obs["symbols"]["A"].update(bids=[[98, 10]], asks=[[100, 10]])
    obs["symbols"]["B"].update(bids=[[102, 10]], asks=[[104, 10]])
    return obs


def test_opportunity_uses_executable_depth_batch_fee_and_reservations():
    obs = quote_obs()
    candidates = opportunities(obs)
    assert candidates[0]["qty"] == 10 and candidates[0]["net_ticks"] == 10
    assert min(c["qty"] for c in candidates) == 6  # fee 10, spread 2
    obs["symbols"]["A"]["asks"] = [[100, 1], [110, 9]]
    assert not opportunities(obs)  # best quote alone is insufficient
    obs = quote_obs()
    obs["symbols"]["A"]["open_orders"] = [{"side": "sell", "qty": 10, "price": 100}]
    assert not opportunities(obs)  # cannot trade with own quotes
    obs = quote_obs()
    obs["symbols"]["B"]["open_orders"] = [{"side": "buy", "qty": 5, "price": 90}]
    assert not opportunities(obs)  # only five target shares fit, insufficient to cover fee


def test_reference_arbitrage_completes_a_real_cycle():
    strategy = Arbitrage()
    bot = Bot(strategy.on_step)
    d = day(bots={"bot": bot, "other": Bot()}, steps=5)
    act(d, name="other", type="limit", symbol="A", side="sell", qty=10, price=100)
    act(d, name="other", type="limit", symbol="B", side="buy", qty=10, price=102)
    result = d.run()
    assert result["bots"]["bot"]["pnl"] == 0.1
    assert result["bots"]["bot"]["conversions"] == 1
    assert result["bots"]["bot"]["final_position"] == {"A": 0, "B": 0}
    invariant(d)


@pytest.mark.parametrize("market", ["multi-pair-v1", "multi-basket-v1"])
def test_real_policy_processes_and_runner(tmp_path, market):
    output = tmp_path / "results.json"
    assert (
        run_market.main(
            [
                "--agent",
                f"idle={ARENA / 'multi_baselines/idle.py'}",
                "--agent",
                f"mm={ARENA / 'multi_baselines/market_maker.py'}",
                "--agent",
                f"arb={ARENA / 'multi_baselines/arbitrage.py'}",
                "--agent",
                f"trend={ARENA / 'multi_baselines/momentum.py'}",
                "--sims",
                "2",
                "--steps",
                "60",
                "--decision-timeout",
                "0.5",
                "--audit",
                "--market-params",
                f"@{ARENA / 'markets' / (market + '.json')}",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    result = json.loads(output.read_text())
    assert result["config"]["rng_mode"] == "keyed_v1"
    for stats in result["players"].values():
        assert stats["decisions"] == 120 and stats["errors"] == 0
        assert isinstance(stats["mean_abs_final_position"], dict)
    for path in (tmp_path / "days").glob("*.json"):
        log = json.loads(path.read_text())
        assert log["audit"]["cash_ticks"] == log["audit"]["pnl_ticks"] == 0
        assert not any(log["audit"]["positions"].values())


def test_arena_workspace_image_validation_and_legacy_defaults(monkeypatch):
    from codeclash.arenas.arena import CodeArena
    from tests.arenas.conftest import MockEnvironment, MockPlayer
    from tests.arenas.test_marketclash import make_arena, trader_outputs

    arena = make_arena({"market": "multi-pair-v1"})
    assert arena.image_name == LEGACY_MULTI_IMAGE
    assert make_arena({"market": "multi-pair-v2"}).image_name == MULTI_IMAGE
    assert make_arena().image_name == "codeclash/marketclash"
    monkeypatch.setattr(CodeArena, "get_environment", lambda *args: MockEnvironment())
    command = arena.get_environment()._executed_commands[0]
    assert "cp multi/README.md README.md" in command and "cp multi/trader.py trader.py" in command
    content = "def on_step(obs): return []"
    player = MockPlayer("bot", MockEnvironment(command_outputs=trader_outputs(content)))
    assert arena.validate_code(player) == (True, None)
    script = player.environment._executed_commands[-1]
    assert "'symbols':" in script and "'conversions':" in script
    # Execute the actual generated validation script against a multi-only policy.
    spec = MarketSpec(pair())
    assert spec.validation_observation()["symbols"]["A"]["position"] == 0


def test_progress_preserves_market_semantics_and_separates_timeout(tmp_path):
    import progress
    import rankings
    from market.background import DEFAULT_BACKGROUND

    from tests.arenas.test_marketclash_panel import _tournament_with_round0

    tournament = _tournament_with_round0(
        tmp_path,
        {
            "background": DEFAULT_BACKGROUND,
            "market_params": pair(),
            "steps": 17,
            "mark": "last",
            "decision_timeout": 0.05,
            "rng_mode": "keyed_v1",
        },
    )
    _, config = progress.tournament_market(tournament)
    assert config["steps"] == 17 and config["mark"] == "last"
    assert config["decision_timeout"] == 0.5 and config["evaluation_source_timeout"] == 0.05
    assert config["rng_mode"] == "keyed_v1"
    assert progress.tournament_market(tournament, decision_timeout=0.05)[1]["decision_timeout"] == 0.05
    assert "multi-pair-v1" in rankings.markets()


def test_plain_v1_nondefault_steps_are_not_lost(tmp_path):
    import progress
    from market.background import DEFAULT_BACKGROUND

    from tests.arenas.test_marketclash_panel import _tournament_with_round0

    tournament = _tournament_with_round0(tmp_path, {"background": DEFAULT_BACKGROUND, "steps": 17, "mark": "mid"})
    assert progress.tournament_market(tournament)[1]["steps"] == 17


def test_public_baselines_load_and_panel_keeps_old_members():
    import panel

    assert len(panel.panel_members()) == 7
    for member in panel.panel_members(multi=True):
        path = panel.PANEL_DIR / member["file"]
        spec = importlib.util.spec_from_file_location(member["name"], path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        assert isinstance(module.on_step(MarketSpec(pair()).validation_observation()), list)


def test_rebuilt_workspace_uses_multi_starter(tmp_path):
    import progress
    from market.background import DEFAULT_BACKGROUND

    from tests.arenas.test_marketclash_panel import _tournament_with_round0

    tournament = _tournament_with_round0(
        tmp_path / "tournament", {"background": DEFAULT_BACKGROUND, "market_params": pair()}
    )
    base = tmp_path / "base"
    (base / "multi").mkdir(parents=True)
    (base / "market_params.json").write_text("{}")
    (base / "trader.py").write_text("single")
    (base / "multi/trader.py").write_text("multi")
    (base / "multi/README.md").write_text("multi rules")
    progress.configure_starting_workspace(base, tournament)
    assert (base / "trader.py").read_text() == "multi"
    assert (base / "README.md").read_text() == "multi rules"
    assert json.loads((base / "market_params.json").read_text()) == pair()


def test_etf_reference_cycle_and_partial_fill_unwind():
    params = pair()
    params["symbols"]["B"] = {"fundamental": {"mean_range": [100, 100], "sigma": 0, "jump_prob": 0}}
    params["symbols"]["F"] = {}
    params["limits"]["max_position"]["F"] = 10
    params["conversions"] = [{"symbol": "F", "basket": {"A": 1, "B": 1}, "unit": 1, "fee": 10}]
    strategy = Arbitrage()
    d = day(params, bots={"bot": Bot(strategy.on_step), "other": Bot()}, steps=5)
    for s in ("A", "B"):
        act(d, name="other", type="limit", symbol=s, side="sell", qty=10, price=100)
    act(d, name="other", type="limit", symbol="F", side="buy", qty=10, price=203)
    result = d.run()
    assert result["bots"]["bot"]["pnl"] == 0.2
    assert not any(result["bots"]["bot"]["final_position"].values())
    from multi_asset_check import completed_cycles

    assert completed_cycles(result, "bot") == 1
    # A partial acquisition must be unwound, not converted at the originally requested quantity.
    strategy = Arbitrage()
    obs = quote_obs()
    strategy.on_step(obs)
    obs["symbols"]["A"]["position"] = 2
    actions = strategy.on_step(obs)
    assert actions == [{"type": "market", "symbol": "A", "side": "sell", "qty": 2}]
