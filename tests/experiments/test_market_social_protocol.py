import copy

import pytest

from codeclash.experiments.market_social.protocol import actor_order, decide, feedback, seed_registry


def result(a, b, *, days=(1,), unhealthy=False):
    return {
        "day_seeds": list(days),
        "scenario": {"steps": 1000},
        "days": [
            {
                "seed": seed,
                "bots": {
                    "A": {"pnl_ticks": a, "final_position": 0, "errors": int(unhealthy)},
                    "B": {"pnl_ticks": b, "final_position": 0},
                },
            }
            for seed in days
        ],
    }


@pytest.mark.parametrize(
    ("condition", "actor", "a", "b", "accepted"),
    [
        ("cooperative", "A", 1200, 1400, True),
        ("relative", "A", 1200, 1400, False),
        ("relative", "A", 900, 600, True),
        ("relative", "B", 900, 600, False),
        ("cooperative", "B", 1000, 1000, False),
        ("cooperative", "A", 1001, 1000, True),
    ],
)
def test_acceptance_examples(condition, actor, a, b, accepted):
    decision = decide(condition, actor, result(1000, 1000), result(a, b))
    assert decision["accepted"] is accepted


def test_integer_comparison_does_not_round_small_daily_mean():
    old = result(0, 0, days=(1, 2, 3, 4))
    new = copy.deepcopy(old)
    new["days"][0]["bots"]["A"]["pnl_ticks"] = 1
    assert decide("cooperative", "A", old, new)["accepted"]


def test_unhealthy_candidate_cannot_win_by_crashing_other():
    decision = decide("relative", "B", result(10, 10), result(-100000, 10, unhealthy=True))
    assert not decision["accepted"]
    assert decision["reason"] == "unhealthy_candidate_pair"


def test_unhealthy_old_version_can_be_repaired():
    assert decide("cooperative", "A", result(0, 0, unhealthy=True), result(1, 1))["accepted"]


def test_unmatched_days_rejected():
    with pytest.raises(ValueError, match="identical days"):
        decide("relative", "A", result(1, 1), result(2, 1, days=(2,)))


def test_feedback_cannot_expose_seeds_or_host_audit():
    raw = result(100, 200)
    raw["days"][0]["audit"] = {"fundamental": [5000]}
    raw["test_seeds"] = [777]
    assert feedback(raw) == {
        "bots": {
            actor: {
                "pnl_by_day": [pnl],
                "final_position": [0],
                "errors": 0,
                "timeouts": 0,
                "disabled": 0,
                "rejected": 0,
            }
            for actor, pnl in (("A", 1), ("B", 2))
        }
    }


def test_seed_registry_and_order():
    registry = seed_registry(7, 6, 5, 4, 32)
    all_seeds = registry["engineering"] + registry["pilot"] + registry["test"]
    all_seeds += [s for block in registry["development"].values() for days in block.values() for s in days]
    assert len(all_seeds) == len(set(all_seeds))
    assert registry == seed_registry(7, 6, 5, 4, 32)
    assert actor_order(0, 1) == actor_order(1, 2) == ("A", "B")
    assert actor_order(1, 1) == actor_order(0, 2) == ("B", "A")
