"""Recompute the revised native-protocol budget; no simulations or model calls.

Run from any directory: python3 path/to/audit_native_budget.py
Inputs are frozen in this experiment's configs/ directory.
"""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--design", type=Path, default=ROOT / "configs/design-current.json")
parser.add_argument("--output", type=Path, default=ROOT / "analysis/current-budget.json")
args = parser.parse_args()
design_path = args.design
design = json.loads(design_path.read_text())
markets = json.loads((ROOT / "configs/markets.json").read_text())
capacity = json.loads((ROOT / "analysis/server-capacity-summary.json").read_text())
protocol = design["protocol_revision"]
assert protocol["main_rounds"] == 15
assert protocol["step_limit"] == 30
assert protocol["initial_round"] == 0
assert protocol["initial_round_uses_model"] is False
assert protocol["cost_limit_usd_per_agent_round"] == 1
seats = design["evaluation"]["seat_assignments"]
assert design["development_seat_assignments_per_seed"] == seats == 2
out = {"design_sha256": hashlib.sha256(design_path.read_bytes()).hexdigest(),
       "scope": "Planned main simulations and edit episodes; excludes agent-initiated tests, calibration and API latency.",
       "stages": {}}


def check(actual, expected, label):
    assert actual == expected, (label, actual, expected)


stages = ["startup", "pilot", "formal"]
if "duration_extension" in design:
    stages.append("duration_extension")
if "budget_grid" in design:
    stages.append("budget_grid")
for stage in stages:
    spec = design[stage]
    reps = spec["repeats_per_condition"]
    conditions = spec["conditions"]
    assert len({c["id"] for c in conditions}) == len(conditions)
    dev_seeds = spec.get("development_seed_count", markets["budget_seed_counts"].get(stage))
    test_seeds = spec.get("test_seed_count", design["evaluation"]["test_seed_counts"].get(stage))
    expected_rounds = {"startup": 3, "pilot": 3, "formal": 15, "duration_extension": 25}.get(stage)
    by_model = Counter()
    main = forks = checkpoints = new_dev = initial = new_frozen = model_turns = 0
    anchor_breakdown = Counter()
    extra = 0
    for condition in conditions:
        rounds = condition["rounds"]
        steps = condition.get("step_limit", protocol["step_limit"])
        if stage == "budget_grid":
            assert rounds in spec["round_values"] and steps in spec["step_limit_values"]
            assert condition["composition"] == {"D41": 4} and condition["market"] == "S5"
        else:
            check(rounds, expected_rounds, f"{stage} rounds")
        points = condition["full_evaluation_rounds"]
        assert len(points) == len(set(points)) and all(1 <= p <= rounds for p in points)
        k = sum(condition["composition"].values())
        main += reps * k * rounds
        model_turns += reps * k * rounds * steps
        initial += reps * dev_seeds * seats
        for model, count in condition["composition"].items():
            by_model[model] += reps * count * rounds
        dev = reps * (rounds + 1) * dev_seeds * seats
        if condition["module"] != "feedback_anchor":
            cp = reps * k * len(points)
            checkpoints += cp
            new_dev += dev
            eval_days_per_checkpoint = len(design["evaluation"]["new_module_markets"]) * len(design["evaluation"]["opponents"]) * test_seeds * seats
            new_frozen += cp * eval_days_per_checkpoint
            if stage == "formal":
                extra += reps * k * design["evaluation"]["budget_checkpoints_per_trajectory_max"] * eval_days_per_checkpoint
            continue
        fork_points = len(condition["fork_rounds"])
        # Each fork: 3 feedback conditions x 2 generations, plus the original
        # code; evaluated against 2 feedback opponents and 4 unseen opponents.
        fork_episodes = reps * fork_points * k * 3 * 2
        forks += fork_episodes
        model_turns += fork_episodes * steps
        for model, count in condition["composition"].items():
            by_model[model] += reps * fork_points * count * 3 * 2
        anchor_breakdown.update({
            "development_including_r0": dev,
            "frozen_all_rounds": reps * k * len(points) * len(design["evaluation"]["anchor_markets"]) * len(design["evaluation"]["opponents"]) * test_seeds * seats,
            "paired_edit_deltas": reps * (rounds - 1) * k * (dev_seeds + 2 * test_seeds) * seats,
            "branch_feedback": reps * fork_points * k * 2 * dev_seeds * seats,
            "branch_scoring": reps * fork_points * k * 7 * 6 * test_seeds * seats,
        })
    total = main + forks
    counts = {"conditions": len(conditions), "independent_development_runs": len(conditions) * reps,
              "main_submissions": main, "fork_submissions": forks, "total_submissions": total,
              "max_model_turns": model_turns,
              "max_http_attempts": model_turns * (1 + design["request_caps"]["transport_retries"])}
    for key, value in counts.items():
        check(value, spec["counts"][key], f"{stage}.{key}")
    anchor_days = sum(anchor_breakdown.values())
    days = new_dev + new_frozen + anchor_days
    if stage == "startup":
        for key, value in {"development_simulation_days": new_dev, "frozen_simulation_days": new_frozen,
                           "total_simulation_days": days, "initial_round_simulation_days": initial}.items():
            check(value, spec["counts"][key], f"{stage}.{key}")
    else:
        check(checkpoints, spec["counts"]["new_module_checkpoints"], stage + ".checkpoints")
        expected_budget = {"main_and_fork_submissions_by_model": dict(by_model),
                           "reference_anchor_breakdown": dict(anchor_breakdown),
                           "reference_anchor_simulation_days": anchor_days,
                           "new_module_development_simulation_days": new_dev,
                           "initial_round_simulation_days": initial,
                           "new_module_frozen_simulation_days": new_frozen,
                           "additional_budget_checkpoint_simulation_days_upper": extra,
                           "scheduled_simulation_days": days,
                           "simulation_days_including_extra_checkpoint_upper": days + extra}
        for key, value in expected_budget.items():
            check(value, spec["budget"][key], f"{stage}.{key}")
    fast = capacity["combined_days_per_second_by_workload"]["S5-K2"]
    slow = capacity["combined_days_per_second_by_workload"]["S5-K10"]
    mixed = capacity["combined_mixed_days_per_second"]

    def forecast(frozen):
        rest = new_dev + anchor_days
        return {"seconds_at_measured_rate_low": frozen / mixed + rest / fast,
                "seconds_at_measured_rate_high": frozen / mixed + rest / slow,
                "seconds_at_70pct_rate": (frozen / mixed + rest / slow) / 0.7}

    out["stages"][stage] = {**counts, "submissions_by_model": dict(by_model),
        "initial_round_simulation_days": initial, "new_module_development_simulation_days": new_dev,
        "new_module_frozen_simulation_days": new_frozen, "reference_anchor_breakdown": dict(anchor_breakdown),
        "scheduled_simulation_days": days, "extra_simulation_days_upper": extra,
        "simulation_days_including_extra_upper": days + extra,
        "simulation_forecast": forecast(new_frozen), "forecast_with_extra_upper": forecast(new_frozen + extra)}

if "combined_research" in design:
    combined = design["combined_research"]
    components = [out["stages"][key] for key in combined["components"]]
    keys = ["conditions", "independent_development_runs", "main_submissions", "fork_submissions",
            "total_submissions", "max_model_turns", "max_http_attempts", "scheduled_simulation_days"]
    calculated = {key: sum(c[key] for c in components) for key in keys}
    calculated["simulation_days_including_extra_checkpoint_upper"] = sum(c["simulation_days_including_extra_upper"] for c in components)
    shared = Counter()
    if "budget_grid" in design:
        grid = design["budget_grid"]
        pairs = {(c["rounds"], c["step_limit"]) for c in grid["conditions"]}
        assert pairs == {(r, t) for r in grid["round_values"] for t in grid["step_limit_values"]}
        assert len(pairs) == len(grid["conditions"]) == 35
        main_conditions = {c["id"]: c for c in design["formal"]["conditions"]}
        for c in grid["conditions"]:
            if not c.get("reuse_formal_condition"):
                continue
            original = main_conditions[c["reuse_formal_condition"]]
            assert all(c[k] == original[k] for k in ("rounds", "composition", "market"))
            assert c["step_limit"] == original.get("step_limit", protocol["step_limit"])
            n = grid["repeats_per_condition"]
            assert n == design["formal"]["repeats_per_condition"]
            assert grid["development_seed_count"] == markets["budget_seed_counts"]["formal"]
            assert grid["test_seed_count"] == design["evaluation"]["test_seed_counts"]["formal"]
            assert set(c["full_evaluation_rounds"]) <= set(original["full_evaluation_rounds"])
            k = sum(c["composition"].values())
            episodes = n * k * c["rounds"]
            dev = n * (c["rounds"] + 1) * grid["development_seed_count"] * seats
            frozen = n * k * len(c["full_evaluation_rounds"]) * len(design["evaluation"]["new_module_markets"]) * len(design["evaluation"]["opponents"]) * grid["test_seed_count"] * seats
            shared.update({"conditions": 1, "independent_development_runs": n,
                           "main_submissions": episodes, "fork_submissions": 0, "total_submissions": episodes,
                           "max_model_turns": episodes * c["step_limit"],
                           "max_http_attempts": episodes * c["step_limit"] * (1 + design["request_caps"]["transport_retries"]),
                           "development_simulation_days": dev, "frozen_simulation_days": frozen,
                           "scheduled_simulation_days": dev + frozen,
                           "simulation_days_including_extra_checkpoint_upper": dev + frozen})
        check(dict(shared), combined["shared_with_formal"], "combined.shared")
        check(grid["counts"]["conditions"] - shared["conditions"], grid["counts"]["new_conditions_beyond_formal"], "grid.new_conditions")
        check(grid["counts"]["independent_development_runs"] - shared["independent_development_runs"], grid["counts"]["new_independent_development_runs"], "grid.new_runs")
    for key in calculated:
        calculated[key] -= shared[key]
    for key, value in calculated.items():
        check(value, combined[key], "combined." + key)
    for field in ("simulation_forecast", "forecast_with_extra_upper"):
        calculated[field] = {key: sum(c[field][key] for c in components) for key in components[0][field]}
        shared_low = shared["frozen_simulation_days"] / mixed + shared["development_simulation_days"] / fast
        shared_high = shared["frozen_simulation_days"] / mixed + shared["development_simulation_days"] / slow
        calculated[field]["seconds_at_measured_rate_low"] -= shared_low
        calculated[field]["seconds_at_measured_rate_high"] -= shared_high
        calculated[field]["seconds_at_70pct_rate"] -= shared_high / 0.7
    if shared:
        calculated["shared_with_formal"] = dict(shared)
    out["combined_research"] = calculated

output = args.output
output.write_text(json.dumps(out, indent=2) + "\n")
for stage, result in out["stages"].items():
    f = result["simulation_forecast"]
    print(f"{stage}: {result['total_submissions']:,} edit episodes; {result['scheduled_simulation_days']:,} main simulation days; "
          f"{f['seconds_at_measured_rate_low']/3600:.2f}–{f['seconds_at_measured_rate_high']/3600:.2f} hours measured-rate projection; "
          f"{f['seconds_at_70pct_rate']/3600:.2f} hours at 70%")
print("All manifest arithmetic checks passed.")
