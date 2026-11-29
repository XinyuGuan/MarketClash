import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest

from codeclash.experiments.market_generalization.protocol import (
    day_schedule,
    jobs,
    paired_scores,
    project_day,
    public_day,
)
from codeclash.experiments.market_generalization.train import Scheduler, frozen_config, initialize, starter

ROOT = Path(__file__).resolve().parents[2]


def design():
    return json.loads((ROOT / "docs/plans/code-adaptation-generalization-design.json").read_text())


def markets():
    return json.loads((ROOT / "docs/plans/code-adaptation-generalization-markets.json").read_text())


def test_complete_grid_no_prefix_substitutions():
    grid = jobs(design())
    assert len(grid) == len({j["run_id"] for j in grid}) == 420
    assert Counter((j["rounds"], j["step_limit"]) for j in grid) == {
        (r, t): 12 for r in (5, 10, 15, 20, 25) for t in (15, 20, 25, 30, 35, 40, 45)
    }
    assert (grid[0]["rounds"], grid[0]["step_limit"]) == (5, 15)
    assert sum(4 * j["rounds"] for j in grid) == 25200


def test_seats_are_real_balanced_identities_and_seeds_are_private_independent():
    schedule = day_schedule("secret", 1, 32, 4)
    assert schedule == day_schedule("secret", 1, 32, 4)
    assert len(schedule) == 64
    assert len({a["seed"] for a in schedule}) == 32
    for d in range(32):
        a, b = schedule[2 * d : 2 * d + 2]
        assert a["seed"] == b["seed"]
        assert a["bindings"] != b["bindings"]
    for actor in ("p0", "p1", "p2", "p3"):
        assert Counter(seat for a in schedule for seat, p in a["bindings"].items() if p == actor) == {
            f"seat{i}": 16 for i in range(4)
        }
    seeds = {a["seed"] for a in schedule}
    assert seeds.isdisjoint(a["seed"] for a in day_schedule("secret", 2, 32, 4))
    assert seeds.isdisjoint(a["seed"] for a in day_schedule("other", 1, 32, 4))
    excluded = day_schedule("secret", 1, 32, 4, excluded_seeds=seeds)
    assert seeds.isdisjoint(a["seed"] for a in excluded)
    assert len({a["seed"] for a in excluded}) == 32


def test_projection_removes_hidden_valuation_other_accounts_and_injected_fields():
    raw = {
        "n_steps": 3,
        "prices": {"A": [1, 2]},
        "trades": {"A": []},
        "seed": "SECRET",
        "fundamental": "SECRET",
        "mark_price": "SECRET",
        "audit": "SECRET",
        "bots": {
            "seat0": {
                "pnl": 1,
                "final_position": {"A": 2},
                "fill_log": ["mine"],
                "equity_curve": "SECRET",
                "max_drawdown": "SECRET",
                "new_field": "SECRET",
            },
            "seat1": {"pnl": 2, "final_position": "SECRET", "fill_log": "SECRET"},
        },
        "conversions": [{"participant": "seat0", "qty": 1}, {"participant": "seat1", "qty": "SECRET"}],
        "rejects": [{"participant": "seat1", "reason": "SECRET"}],
    }
    binding = {"seat0": "p1", "seat1": "p0"}
    projected = project_day(raw, binding, "p1", 0, 1)
    assert projected["scores"] == {"p1": 1, "p0": 2}
    assert projected["own"]["fill_log"] == ["mine"]
    assert "SECRET" not in json.dumps(projected)
    assert "SECRET" not in json.dumps(public_day(raw))
    assert "seat0" not in json.dumps(projected)


def test_paired_samples_not_double_counted():
    scores = paired_scores(
        [
            {"day": 0, "scores": {"p0": 2}},
            {"day": 0, "scores": {"p0": 4}},
            {"day": 1, "scores": {"p0": 6}},
            {"day": 1, "scores": {"p0": 8}},
        ]
    )
    assert scores["p0"]["pnl_by_day"] == [3, 7]
    assert scores["p0"]["mean_pnl"] == 5
    assert scores["p0"]["standard_error"] == pytest.approx(2)
    with pytest.raises(ValueError):
        paired_scores([{"day": 0, "scores": {"p0": 2}}])


def test_resolved_paper_budget_and_public_starter(tmp_path):
    config = frozen_config(design(), markets())
    assert config["agent"]["cost_limit"] == 1
    assert config["agent"]["step_limit"] == 30
    assert "max_tokens" not in config["model"]["model_kwargs"]
    assert "temperature" not in config["model"]["model_kwargs"]
    target = starter(tmp_path, config)
    files = [str(p.relative_to(target)) for p in target.rglob("*")]
    assert "trader.py" in files
    assert not any("engine" in p or "baseline" in p or "simulation" in p for p in files)
    public = json.loads((target / "market_params.json").read_text())
    assert public["symbols"] == ["A", "B", "C1", "C2", "C3"]
    assert public["limits"]["max_order_qty"] == 10
    assert "fundamental" not in public
    assert "run_market.py" not in (target / "README.md").read_text()


def test_completed_or_interrupted_edit_never_repeats_paid_calls(tmp_path, monkeypatch):
    from codeclash.utils import environment

    def forbidden(*args, **kwargs):
        raise AssertionError("Must not create another editor for an already started paid phase")

    monkeypatch.setattr(environment, "ClashDockerEnvironment", forbidden)
    scheduler = object.__new__(Scheduler)
    scheduler.config = {}
    import threading
    scheduler.root = tmp_path
    scheduler.container_slots = threading.BoundedSemaphore(1)
    output = tmp_path / "rounds/01/players/p0"
    output.mkdir(parents=True)
    (output / "started.json").write_text("{}")
    with pytest.raises(RuntimeError, match="refusing to repeat paid calls"):
        scheduler.edit(tmp_path, {}, "p0", 1)
    (output / "completed.json").write_text('{"completed": true}')
    assert scheduler.edit(tmp_path, {}, "p0", 1) == {"completed": True}


def test_full_seed_registry_is_unique_and_excludes_preflight(tmp_path, monkeypatch):
    from codeclash.experiments.market_generalization import train

    monkeypatch.setattr(train, "command", lambda *a, **k: SimpleNamespace(stdout="sha256:test-image"))
    excluded = {r["seed"] for r in day_schedule("calibration", 0, 200, 4)}
    initialize(tmp_path, design(), markets(), excluded_seeds=excluded)
    registry = json.loads((tmp_path / "private/day-seeds.json").read_text())
    seeds = [s for rounds in registry.values() for values in rounds.values() for s in values]
    assert len(seeds) == len(set(seeds)) == 215040
    assert set(seeds).isdisjoint(excluded)
    assert (tmp_path / "private").stat().st_mode & 0o777 == 0o700
