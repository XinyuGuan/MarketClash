"""Multi-v2 reference isolation, analysis integration, and adversarial accounting checks."""

import copy
import hashlib
import json
import random
import shutil
import sys
from pathlib import Path

import pytest

from tests.arenas.test_marketclash_multi import ARENA, Bot, invariant, pair

sys.path.insert(0, str(ARENA / "tools"))
sys.path.insert(0, str(ARENA / "multi_baselines"))

from market.multi_asset import MultiAssetTradingDay  # noqa: E402
from multi_asset_strategy import Momentum, opportunities  # noqa: E402


def test_runtime_and_docker_context_do_not_ship_reference_solutions():
    runtime = ARENA / "runtime"
    assert not (runtime / "multi_asset_strategy.py").exists()
    for path in runtime.rglob("*.py"):
        source = path.read_text()
        assert "from multi_asset_strategy" not in source
        assert "class Arbitrage" not in source
        assert "def opportunities(" not in source
    docker = (ARENA / "MarketClash.Dockerfile").read_text()
    assert "multi_baselines" not in docker and "/runtime/ /workspace/" in docker
    assert "**/__pycache__/" in (ARENA / "MarketClash.Dockerfile.dockerignore").read_text()


def test_minimal_image_context_excludes_results_references_and_bytecode(tmp_path):
    from codeclash.arenas.marketclash.images import prepare_context

    prepare_context(tmp_path)
    paths = [str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*")]
    assert "codeclash/arenas/marketclash/runtime/run_market.py" in paths
    assert not any("multi_baselines" in p or "multi_asset_strategy" in p or "__pycache__" in p for p in paths)
    assert not (tmp_path / "experiments").exists()


def test_missing_historical_image_is_not_rebuilt_from_new_code(monkeypatch):
    from tests.arenas.test_marketclash import make_arena

    arena = make_arena({"market": "multi-pair-v1"})
    calls = []

    def missing(cmd, **kwargs):
        calls.append(cmd)
        return type("Result", (), {"returncode": 1})()

    monkeypatch.setattr("codeclash.arenas.marketclash.marketclash.subprocess.run", missing)
    with pytest.raises(RuntimeError, match="Restore the frozen"):
        arena.build_image()
    assert calls == [["docker", "image", "inspect", "codeclash/marketclash:multi-v1"]]


def make_finished_run(path):
    path.mkdir(parents=True)
    (path / "outcomes.json").write_text(json.dumps({"players": {p: {"final": f"{p} r1"} for p in ("p", "q")}}))
    for p in ("p", "q"):
        for r in (0, 1):
            directory = path / f"progress/versions/{p}/r{r}"
            directory.mkdir(parents=True)
            (directory / "trader.py").write_text("import helper\ndef on_step(obs): return helper.actions(obs)\n")
            (directory / "helper.py").write_text("def actions(obs): return []\n")


@pytest.mark.parametrize("legacy_outcomes", [True, False])
def test_retest_selects_multi_markets_and_preserves_program_dependencies(tmp_path, legacy_outcomes):
    import retest

    source, out = tmp_path / "run", tmp_path / "retest"
    make_finished_run(source)
    if not legacy_outcomes:
        (source / "outcomes.json").unlink()
        (source / "progress/versions.json").write_text(
            json.dumps([{"player": p, "round": r} for p in ("p", "q") for r in (0, 1)])
        )
    assert (
        retest.main(
            [
                str(source),
                "--out",
                str(out),
                "--markets",
                "multi-pair-v2",
                "--blocks",
                "2",
                "--block-days",
                "3",
                "--plan-only",
            ]
        )
        == 0
    )
    jobs = json.loads((out / "jobs.json").read_text())
    assert len(jobs) == 6
    assert all(job["market"] == "multi-pair-v2" and job["days"] == 3 for job in jobs)
    assert (out / "versions/b01/helper.py").exists()
    assert json.loads(jobs[0]["scenario"]["market_params"])["engine_version"] == "multi-v2"


def test_cross_setting_compares_multi_markets_without_legacy_heldout_files(tmp_path):
    import cross_setting

    source = tmp_path / "run"
    make_finished_run(source)
    (source / "outcomes.json").unlink()
    rows = {}
    for market in ("multi-pair-v2", "multi-basket-v2"):
        for p, value in (("p", 1.0), ("q", 2.0)):
            for r in (0, 1):
                rows[f"{market}-{p}-{r}"] = {
                    "job": {"kind": "static", "player": p, "round": r, "market": market},
                    "days": [{"bots": {"bot": {"pnl": value * r}}}],
                }
    (source / "rankings").mkdir()
    (source / "rankings/results.json").write_text(json.dumps(rows))
    out = tmp_path / "comparison"
    assert cross_setting.main([str(source), "--markets", "multi-pair-v2,multi-basket-v2", "--out", str(out)]) == 0
    comparisons = json.loads(out.with_suffix(".json").read_text())["comparisons"]
    assert len(comparisons) == 1 and comparisons[0]["tau_mean"] == 1.0


def test_round_zero_ignores_macos_metadata_in_real_tournament_archives(tmp_path):
    import io
    import tarfile

    import progress

    (tmp_path / "rounds").mkdir()
    expected = {"steps": 100, "market_params": {"symbols": {"A": {}}}}
    with tarfile.open(tmp_path / "rounds/round_0.tar.gz", "w:gz") as archive:
        for name, data in [
            ("0/game/._market_results.json", b"\x00\x05\x16\x07macOS resource fork"),
            ("0/game/market_results.json", json.dumps({"config": expected}).encode()),
        ]:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    assert progress.round0_config(tmp_path) == expected


def test_audit_without_strategy_dependency_and_optional_trusted_probe():
    params = pair()
    plain = MultiAssetTradingDay({}, seed=7, n_steps=3, market_params=params, background_spec="", audit=True).run()
    called = []

    def probe(obs):
        called.append(obs)
        return opportunities(obs)

    audited = MultiAssetTradingDay(
        {}, seed=7, n_steps=3, market_params=params, background_spec="", audit=True, opportunity_probe=probe
    ).run()
    assert len(called) == 3
    assert plain["audit"] == audited["audit"]
    assert plain["prices"] == audited["prices"]


def test_multi_panel_freezes_helpers_and_copies_self_contained_programs(tmp_path, monkeypatch):
    import panel

    copied = tmp_path / "arena"
    shutil.copytree(ARENA / "panel", copied / "panel")
    shutil.copytree(ARENA / "multi_baselines", copied / "multi_baselines")
    monkeypatch.setattr(panel, "PANEL_DIR", copied / "panel")
    members = panel.panel_members(multi=True)
    assert all(m["sha256"] for m in members)
    assert members[2]["dependencies"]["multi_asset_strategy.py"]["sha256"]
    progress = tmp_path / "progress"
    source = progress / "versions/p/r0"
    source.mkdir(parents=True)
    (source / "trader.py").write_text("def on_step(obs): return []\n")
    (progress / "versions.json").write_text(json.dumps([{"player": "p", "round": 0, "fingerprint": "x"}]))
    monkeypatch.setattr(panel, "select_markets", lambda _: {"test": {"market_params": json.dumps(pair())}})
    target = tmp_path / "panel-run"
    assert panel.main([str(progress), "--out", str(target), "--markets", "test", "--plan-only"]) == 0
    helper = target / "versions/_panel/arbitrage/multi_asset_strategy.py"
    assert helper.read_bytes() == (copied / "multi_baselines/multi_asset_strategy.py").read_bytes()
    (copied / "multi_baselines/multi_asset_strategy.py").write_text("# changed reference\n")
    with pytest.raises(SystemExit, match="changed"):
        panel.panel_members(multi=True)


def test_new_evaluation_mounts_trusted_files_privately(tmp_path, monkeypatch):
    import progress

    params = {**pair(), "engine_version": "multi-v2"}
    (tmp_path / "jobs.json").write_text(json.dumps([{"scenario": {"market_params": json.dumps(params)}}]))
    calls = []
    monkeypatch.setattr(progress.subprocess, "run", lambda command, **kwargs: calls.append(command))
    progress.run_in_docker(tmp_path)
    command = calls[0]
    assert "codeclash/marketclash:multi-v2" in command
    assert f"{ARENA}:/root/marketclash:ro" in command
    assert f"{tmp_path.resolve()}:/root/evaluation" in command
    assert command[-2:] == ["--runtime", "/workspace"]
    assert "/out" not in command


def test_new_chunks_copy_helpers_and_enable_private_bot_directories(tmp_path, monkeypatch):
    import evaluate

    source = tmp_path / "original"
    source.mkdir()
    (source / "trader.py").write_text("import helper\ndef on_step(obs): return helper.actions(obs)\n")
    (source / "helper.py").write_text("def actions(obs): return []\n")
    original_hash = hashlib.sha256((source / "helper.py").read_bytes()).hexdigest()
    captured = []

    def run(cmd, **kwargs):
        captured.append(cmd)
        output = Path(cmd[cmd.index("--output") + 1])
        (output.parent / "days").mkdir(parents=True)
        stats = dict.fromkeys(evaluate.BOT_FIELDS, 0)
        (output.parent / "days/day_0.json").write_text(
            json.dumps({"seed": 1, "background": {}, "bots": {"bot": stats}})
        )
        return type("Result", (), {"returncode": 0})()

    monkeypatch.setattr(evaluate.subprocess, "run", run)
    scenario = evaluate.Scenario(market_params=json.dumps({**pair(), "engine_version": "multi-v2"}))
    for name in ("chunk1", "chunk2"):
        evaluate._run_chunk({"bot": source / "trader.py"}, 1, 1, scenario, tmp_path / name)
    assert all("--isolate-bots" in c for c in captured)
    assert (tmp_path / "chunk1/policies/0/helper.py").read_bytes() == (source / "helper.py").read_bytes()
    assert captured[0][-1] != captured[1][-1]
    assert hashlib.sha256((source / "helper.py").read_bytes()).hexdigest() == original_hash


@pytest.mark.parametrize("mark", ["fundamental", "last", "mid"])
@pytest.mark.parametrize("kind", ["pair", "basket"])
def test_random_actions_preserve_accounts_limits_and_failed_conversions(kind, mark):
    params = json.loads((ARENA / "markets" / f"multi-{kind}-v1.json").read_text())
    rng = random.Random(807)
    symbols = sorted(params["symbols"])

    def policy(obs):
        return [
            {
                "type": rng.choice(("limit", "market", "convert", "cancel", "cancel_all")),
                "symbol": rng.choice([*symbols, "missing"]),
                "side": rng.choice(("buy", "sell", "bad")),
                "qty": rng.choice((1, 2, 31, True, "3", -1)),
                "price": rng.randrange(9900, 10100),
                "order_id": rng.randrange(1, 100),
            }
            for _ in range(6)
        ]

    day = MultiAssetTradingDay(
        {"A": Bot(policy), "B": Bot(policy)}, seed=91, n_steps=80, market_params=params, mark=mark
    )
    apply = day._apply
    counts = {"checks": 0, "conversions": 0}

    def checked(name, action, *, is_bot):
        before = {n: (a.cash, dict(a.positions)) for n, a in day.accounts.items()}
        previous = len(day.conversion_log)
        result = apply(name, action, is_bot=is_bot)
        invariant(day)
        for bot in day.bots:
            for symbol in day.symbols:
                position = day.accounts[bot].positions[symbol]
                orders = day.books[symbol].open_orders(bot)
                assert position + sum(o.qty for o in orders if o.side == "buy") <= day.limits["max_position"][symbol]
                assert position - sum(o.qty for o in orders if o.side == "sell") >= -day.limits["max_position"][symbol]
        if is_bot and action.get("type") == "convert":
            if len(day.conversion_log) == previous:
                assert before == {n: (a.cash, dict(a.positions)) for n, a in day.accounts.items()}
            else:
                counts["conversions"] += 1
        counts["checks"] += 1
        return result

    day._apply = checked
    result = day.run()
    assert counts["checks"] > 900 and counts["conversions"] > 0
    assert sum(v["rejected"] for v in result["bots"].values()) > 100
    if kind == "basket" and mark == "fundamental":
        assert result["mark_price"]["F"] == result["mark_price"]["A"] + result["mark_price"]["B"]


def test_unrelated_symbol_preserves_prices_for_a_policy_that_ignores_it():
    params = json.loads((ARENA / "markets/multi-pair-v1.json").read_text())

    def simulate(params):
        momentum = Momentum()

        def policy(obs):
            obs["symbols"] = {s: obs["symbols"][s] for s in ("A", "B")}
            return momentum.on_step(obs)

        return MultiAssetTradingDay(
            {"bot": Bot(policy)}, seed=19, n_steps=100, market_params=params, reveal_fundamental=True
        ).run()

    original = simulate(params)
    extra = copy.deepcopy(params)
    extra["symbols"]["C"] = {"background": "noise=2,mm=1"}
    extra["limits"]["max_position"]["C"] = 30
    expanded = simulate(extra)
    for key in ("prices", "trades", "fundamental"):
        assert all(original[key][s] == expanded[key][s] for s in ("A", "B"))
    assert original["bots"]["bot"]["pnl"] == expanded["bots"]["bot"]["pnl"]
