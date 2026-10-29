"""Tests for MarketClash's reference panel (tools/panel.py)."""

import json
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[2] / "codeclash" / "arenas" / "marketclash" / "tools"
sys.path.insert(0, str(TOOLS_DIR))

import panel  # noqa: E402


def test_panel_is_frozen():
    # Every member still matches the hash recorded when the panel was fixed.
    members = panel.panel_members()

    assert [m["name"] for m in members][:4] == ["starter", "inventory_mm", "momentum", "mean_reversion"]
    assert len(members) == 7


def test_held_out_expands_to_every_configuration():
    selected = panel.select_markets(["v2", "held-out"])

    assert list(selected)[0] == "v2"
    assert len(selected) > 1 and all(m.startswith("held-out ") for m in list(selected)[1:])


def _days(pnls):
    return {"days": [{"bots": {"bot": {"pnl": p}}} for p in pnls]}


def test_report_averages_members_day_by_day():
    versions = [
        {"player": "a", "round": 0, "label": "a r0"},
        {"player": "a", "round": 3, "label": "a r3"},
        {"player": "b", "round": 2, "label": "b r2"},
    ]
    members = [{"name": "m1"}, {"name": "m2"}]
    static = {"a r0": [1, 2], "a r3": [4, 6], "b r2": [0, 0]}
    lineups = {"a r0": ([0, 0], [2, 2]), "a r3": ([3, 5], [1, 1]), "b r2": ([9, 9], [9, 9])}
    results = {}
    for v in versions:
        results[panel._key("static", v, "v2")] = _days(static[v["label"]])
        for m, pnls in zip(members, lineups[v["label"]], strict=True):
            results[panel._key("panel", v, "v2", m["name"])] = _days(pnls)

    out = panel.report(versions, ["v2"], members, results)

    assert out["scores"]["a r3"]["v2"]["panel"].startswith("+2.50")  # days (3+1)/2 = 2 and (5+1)/2 = 3
    assert out["scores"]["a r3"]["v2"]["m1"].startswith("+4.00")
    assert out["final_minus_starter"]["a r3"]["v2"]["static"].startswith("+3.50")
    assert out["final_minus_starter"]["b r2"]["v2"]["panel"].startswith("+8.00")
    assert json.dumps(out)


def test_protocol_outcomes_pair_days_across_markets():
    import outcomes

    versions = [
        {"player": "a", "round": 0, "label": "a r0"},
        {"player": "a", "round": 2, "label": "a r2"},
        {"player": "b", "round": 1, "label": "b r1"},
    ]
    pnl = {  # per version: training market t, held-out h1 and h2, two days each
        "a r0": {"t": [1, 1], "h1": [0, 0], "h2": [2, 2]},
        "a r2": {"t": [5, 3], "h1": [0, 2], "h2": [0, 0]},
        "b r1": {"t": [2, 2], "h1": [4, 4], "h2": [6, 6]},
    }

    def static(v, m):
        return pnl[v["label"]][m]

    def panel(v, m):
        return [x + 10 for x in pnl[v["label"]][m]]

    out = outcomes.outcomes(versions, static, panel, "t", ["h1", "h2"])

    a, b = out["players"]["a"], out["players"]["b"]
    assert a["delta_train"].startswith("+3.00") and a["delta_held"].startswith("-0.50")
    assert a["transfer_gap"].startswith("+3.50")  # days (4 - -1) and (2 - 0)
    assert b["transfer_gap"].startswith("-3.00") and b["kendall_tau_train_vs_held"] is None
    assert out["model_comparison"]["level"] == 0.95
    assert out["model_comparison"]["pairs"]["a r2 - b r1"].startswith("-4.50")


def _tournament_with_round0(tmp_path, config):
    import io
    import tarfile

    rounds = tmp_path / "rounds"
    rounds.mkdir(parents=True)
    data = json.dumps({"config": config}).encode()
    with tarfile.open(rounds / "round_0.tar.gz", "w:gz") as tar:
        info = tarfile.TarInfo("0/market_results.json")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    return tmp_path


def test_tournaments_are_scored_in_their_own_market(tmp_path):
    import progress
    from evaluate import market_json
    from market.background import DEFAULT_BACKGROUND

    v2 = json.loads(market_json("v2"))
    played_v2 = _tournament_with_round0(tmp_path / "c7", {"background": DEFAULT_BACKGROUND, "market_params": v2})
    played_v1 = _tournament_with_round0(tmp_path / "c6", {"background": DEFAULT_BACKGROUND})

    label, scenario = progress.tournament_market(played_v2)
    assert label == "v2" and scenario["market_params"] == market_json("v2")
    assert progress.tournament_market(played_v1) is None  # C6: the engine's defaults, jobs keep their keys
    # Versions are rebuilt from the workspace the arena started (market_file), not from the shipped default.
    from codeclash.arenas.marketclash.marketclash import market_file

    assert progress.starting_market_file(played_v2) == market_file(v2)
    assert progress.starting_market_file(played_v1) == market_file({})
    versions = [{"player": p, "round": 0, "fingerprint": "x"} for p in ("a", "b")]
    jobs = progress.plan_jobs(versions, (label, scenario))
    assert all(job["market"] == "v2" and job["scenario"] == scenario for job in jobs)
