"""No-LLM fixed-probe precision audit for S5, alongside the native engineering pilot."""

import argparse
import json
import math
import shutil
import statistics
import tarfile
from concurrent.futures import as_completed
from pathlib import Path

from codeclash.experiments.market_social.artifacts import atomic_json

from .protocol import day_schedule, paired_scores, read_json
from .train import ACTORS, RUNTIME, Scheduler, event, now


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True, help="Frozen engineering run root")
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--days", type=int, default=200)
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    args.root.mkdir(parents=True, exist_ok=True)
    scheduler = Scheduler(args.source, args.workers)
    reference = RUNTIME.parent / "multi_baselines"
    schedule = day_schedule("generalization-calibration-only-20261128", 0, args.days, 4)
    probes = {
        "base": "",
        "wider_quotes": "\n    for a in actions:\n        if a.get('type') == 'limit':\n            a['price'] += -2 if a['side'] == 'buy' else 2\n",
        "smaller_size": "\n    for a in actions:\n        if a.get('type') == 'limit':\n            a['qty'] = max(1, a['qty'] // 2)\n",
    }
    output = {
        "started_utc": now(),
        "days": args.days,
        "llm_calls": 0,
        "source_config": str(args.source / "config.json"),
        "probes": probes,
        "results": {},
    }
    atomic_json(args.root / "definition.json", output)
    scores = {}
    for probe, transform in probes.items():
        out = args.root / probe
        if (out / "completed.json").exists():
            scores[probe] = read_json(out / "completed.json")["scores"]
            continue
        out.mkdir(exist_ok=True)
        snapshots = {}
        for actor, strategy in zip(ACTORS, ["market_maker", "arbitrage", "momentum", "idle"], strict=True):
            workspace = out / "workspaces" / actor
            workspace.mkdir(parents=True, exist_ok=True)
            shutil.copy2(reference / "multi_asset_strategy.py", workspace / "multi_asset_strategy.py")
            shutil.copy2(reference / f"{strategy}.py", workspace / "trader.py")
            if actor == "p0" and transform:
                (workspace / "trader.py").write_text(
                    "from multi_asset_strategy import market_maker\n\ndef on_step(obs):\n    actions = market_maker(obs)\n"
                    + transform
                    + "    return actions\n"
                )
            archive = out / f"{actor}.tar.gz"
            with tarfile.open(archive, "w:gz") as stream:
                stream.add(workspace, arcname=".")
            snapshots[actor] = archive
        groups = {}
        for row in schedule:
            groups.setdefault(tuple(row["bindings"].items()), []).append(row)
        futures = [
            scheduler.simulations.submit(scheduler.batch, out, snapshots, rows[i : i + 4])
            for rows in groups.values()
            for i in range(0, len(rows), 4)
        ]
        records = []
        for future in as_completed(futures):
            records.extend(future.result())
        assert all(
            b["decisions"] == 1000 and b["errors"] == 0 and b["timeouts"] == 0
            for row in records
            for b in row["bots"].values()
        ), "Reference execution errors"
        scores[probe] = paired_scores(records)
        atomic_json(out / "completed.json", {"scores": scores[probe], "completed_utc": now()})
        event(args.root, "probe_completed", probe=probe, simulation_days=len(records))
    for probe in probes:
        if probe == "base":
            continue
        deltas = [
            a - b for a, b in zip(scores[probe]["p0"]["pnl_by_day"], scores["base"]["p0"]["pnl_by_day"], strict=True)
        ]
        sd = statistics.stdev(deltas)
        mean = statistics.fmean(deltas)
        blocks = {}
        for n in (16, 32, 64, 200):
            block_means = [statistics.fmean(deltas[i : i + n]) for i in range(0, len(deltas) - n + 1, n)]
            blocks[str(n)] = {
                "estimated_95_halfwidth": 1.96 * sd / math.sqrt(n),
                "disjoint_block_means": block_means,
                "block_sign_agreement": statistics.fmean((x > 0) == (mean > 0) for x in block_means)
                if block_means
                else None,
            }
        output["results"][probe] = {
            "paired_mean_change_usd": mean,
            "paired_sd_usd": sd,
            "samples": len(deltas),
            "blocks": blocks,
        }
    output["completed_utc"] = now()
    output["scores"] = scores
    atomic_json(args.root / "result.json", output)
    print(json.dumps(output["results"], indent=2), flush=True)


if __name__ == "__main__":
    main()
