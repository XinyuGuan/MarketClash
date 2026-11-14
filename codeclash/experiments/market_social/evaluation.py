"""Final joint/individual deployment scores; uncertainty uses development blocks."""

import random
import statistics
from pathlib import Path

from .artifacts import atomic_json, digest, exclusive, read_json
from .experiment import load, make_runner
from .protocol import CONDITIONS
from .scheduling import ordered_map


def lineups(pair: dict, references: dict):
    for reference, entry in sorted(references.items()):
        for swap in (0, 1):
            yield {
                "kind": "G",
                "reference": reference,
                "swap": swap,
                "target": ["A", "B"],
                "lineup": {**pair, "reference": entry["snapshot"]},
                "slots": {"A": f"slot{swap}", "B": f"slot{1 - swap}", "reference": "slot2"},
            }
            for actor in ("A", "B"):
                yield {
                    "kind": "I",
                    "reference": reference,
                    "swap": swap,
                    "target": [actor],
                    "lineup": {actor: pair[actor], "reference": entry["snapshot"]},
                    "slots": {actor: f"slot{swap}", "reference": f"slot{1 - swap}"},
                }


def score_run(pair, references, seeds, runner):
    values = {"G": [], "I": []}
    rows = []
    failures = {"errors": 0, "timeouts": 0, "disabled": 0}
    for plan in lineups(pair, references):
        result = runner.evaluate(plan["lineup"], seeds, slots=plan["slots"])
        scores = [sum(day["bots"][actor]["pnl_ticks"] for actor in plan["target"]) / 100 for day in result["days"]]
        values[plan["kind"]].extend(scores)
        for day in result["days"]:
            for actor in plan["lineup"]:
                for key in failures:
                    failures[key] += day["bots"][actor].get(key, 0)
        rows.append({**plan, "cache_key": result["cache_key"], "scores_by_day": scores})
    return {
        "G": statistics.fmean(values["G"]),
        "I": statistics.fmean(values["I"]),
        "observations": {k: len(v) for k, v in values.items()},
        "failures": failures,
        "lineups": rows,
    }


def paired_analysis(scores: list[dict]):
    blocks = {}
    for row in scores:
        if row["condition"] not in CONDITIONS or row["condition"] in blocks.setdefault(row["block"], {}):
            raise ValueError("Invalid/duplicate condition")
        blocks[row["block"]][row["condition"]] = row
    if not blocks or any(set(row) != set(CONDITIONS) for row in blocks.values()):
        raise ValueError("Analysis requires complete paired development blocks")
    out = {
        "unit": "complete_development_block",
        "direction": "relative_minus_cooperative",
        "n_blocks": len(blocks),
        "interval_kind": "exploratory paired block percentile bootstrap",
        "scores": scores,
    }
    for metric in ("G", "I"):
        differences = [row["relative"][metric] - row["cooperative"][metric] for _, row in sorted(blocks.items())]
        rng = random.Random(0)
        draws = sorted(statistics.fmean(rng.choices(differences, k=len(differences))) for _ in range(10000))
        out[metric] = {
            "block_differences": differences,
            "mean_difference": statistics.fmean(differences),
            "sd_difference": statistics.stdev(differences) if len(differences) > 1 else None,
            "exploratory_95_interval": [draws[250], draws[9749]] if len(differences) > 1 else None,
        }
    return out


def evaluate(root: Path):
    with exclusive(root):
        manifest, store = load(root)
        final = read_json(root / "final_submissions.json")
        if final["experiment_id"] != manifest["experiment_id"] or final["hash"] != digest(
            {k: v for k, v in final.items() if k != "hash"}
        ):
            raise ValueError("Final submissions changed")
        expected = {(b, c) for b in range(manifest["config"]["blocks"]) for c in CONDITIONS}
        if {(r["block"], r["condition"]) for r in final["runs"]} != expected or len(final["runs"]) != len(expected):
            raise ValueError("Complete all development runs before final evaluation")
        evaluation_manifest = {
            "experiment_id": manifest["experiment_id"],
            "final_hash": final["hash"],
            "test_seeds": manifest["evaluation_seeds"],
            "references": manifest["references"],
        }
        atomic_json(root / "final_evaluation/manifest.json", evaluation_manifest)

        def evaluate_run(run):
            runner = make_runner(root, manifest, store)
            directory = root / "runs" / f"block-{run['block']}" / run["condition"]
            development = read_json(directory / "development.json")
            if development["final"] != run["final"]:
                raise ValueError("Final snapshot differs from last accepted state")
            result = score_run(run["final"], manifest["references"], manifest["evaluation_seeds"], runner)
            resources = {}
            for round_record in development["rounds"]:
                for name in ("executed_days", "cache_hits"):
                    resources[name] = resources.get(name, 0) + round_record[name]
                for budget in round_record["budgets"].values():
                    for name, value in budget.items():
                        resources[name] = resources.get(name, 0) + value
            row = {**run, **result, "resources": resources}
            atomic_json(root / "final_evaluation" / f"block-{run['block']}-{run['condition']}.json", row)
            return {k: v for k, v in row.items() if k != "lineups"}

        scores = ordered_map(evaluate_run, final["runs"], manifest["config"]["workers"])
        report = {
            "experiment_id": manifest["experiment_id"],
            "engineering": manifest["engineering"],
            "phase": manifest["phase"],
            **paired_analysis(scores),
        }
        atomic_json(root / "analysis.json", report)
        return report
