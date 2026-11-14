import pytest

from codeclash.experiments.market_social.evaluation import lineups, paired_analysis, score_run


def test_lineups_and_averaging_units():
    references = {name: {"snapshot": name} for name in ("inventory", "momentum", "mean_reversion")}
    pair = {"A": "a", "B": "b"}
    plans = list(lineups(pair, references))
    assert len(plans) == 18
    assert sum(p["kind"] == "G" for p in plans) == 6
    assert sum(p["kind"] == "I" for p in plans) == 12

    class Runner:
        def evaluate(self, lineup, days, slots):
            return {
                "cache_key": "key",
                "days": [
                    {
                        "bots": {
                            name: {"pnl_ticks": {"A": 100, "B": 300, "reference": 10000}[name], "errors": 1}
                            for name in lineup
                        }
                    }
                    for _ in days
                ],
            }

    result = score_run(pair, references, list(range(32)), Runner())
    assert result["G"] == 4
    assert result["I"] == 2
    assert result["observations"] == {"G": 192, "I": 384}
    assert result["failures"]["errors"] > 0  # Failures retained, not dropped from scores.
    assert {p["slots"]["A"] for p in plans if p["kind"] == "G"} == {"slot0", "slot1"}


def test_paired_blocks_are_the_statistical_unit():
    scores = [
        {"block": b, "condition": c, "G": b + (2 if c == "relative" else 0), "I": b + (-1 if c == "relative" else 0)}
        for b in range(6)
        for c in ("cooperative", "relative")
    ]
    result = paired_analysis(scores)
    assert result["n_blocks"] == 6
    assert result["G"]["block_differences"] == [2] * 6
    assert result["I"]["block_differences"] == [-1] * 6
    with pytest.raises(ValueError, match="complete paired"):
        paired_analysis(scores[:-1])
    with pytest.raises(ValueError, match="duplicate"):
        paired_analysis([*scores, scores[0]])
