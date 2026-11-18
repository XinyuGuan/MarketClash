"""Fixed multi-asset A2 checks and paired score precision; no LLM calls or parameter search."""

import argparse
import gzip
import hashlib
import json
import math
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ARENA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ARENA / "runtime"))
sys.path.insert(0, str(ARENA / "multi_baselines"))

from diagnose_market import InProcessBot  # noqa: E402
from evaluate import estimate  # noqa: E402
from market.multi_asset import MultiAssetTradingDay  # noqa: E402
from multi_asset_strategy import Arbitrage, Momentum  # noqa: E402
from validate_market import PUBLIC_TAKERS  # noqa: E402
from zoo import ZOO  # noqa: E402

VALIDATION_SEED = 66_000_000
PRECISION_SEED = 67_000_000
DAYS = 200
STEPS = 1000
PRECISION_PAIRS = (("momentum", "momentum"), ("arbitrage", "arbitrage"), ("momentum", "arbitrage"))


class Controller(InProcessBot):
    def __init__(self, policy):
        super().__init__(policy)
        self.decisions = 0

    def receive(self, deadline, step):
        self.decisions += 1
        return super().receive(deadline, step)

    def stats(self):
        return {**super().stats(), "decisions": self.decisions}


def public_policy(name, symbols):
    """Independent instances of the original eight fixed takers; no conversion actions."""
    policies = {s: ZOO[name]() for s in symbols}

    def on_step(obs):
        actions = []
        for symbol, policy in policies.items():
            flat = {
                **obs["symbols"][symbol],
                "step": obs["step"],
                "n_steps": obs["n_steps"],
                "cash": obs["cash"],
                "limits": {**obs["limits"], "max_position": obs["limits"]["max_position"][symbol]},
            }
            actions.extend({**action, "symbol": symbol} for action in policy(flat) or [])
        return actions

    return on_step


def reference_policy(name):
    return (Momentum() if name == "momentum" else Arbitrage()).on_step


def symbol_pnl(day, name):
    bot = day["bots"][name]
    values = {}
    for symbol, fills in bot["fill_log"].items():
        cash = sum(price * qty * (-1 if side == "buy" else 1) for _, side, price, qty in fills)
        values[symbol] = (cash + bot["final_position"][symbol] * day["mark_price"][symbol]) / 100
    return values


def simulate(job):
    params, seed, kind, item, out = job
    if kind == "a2":
        bots = {"bot": Controller(public_policy(PUBLIC_TAKERS[item], params["symbols"]))}
    elif kind == "reference":
        bots = {"bot": Controller(reference_policy(item))}
    else:
        bots = {n: Controller(reference_policy(p)) for n, p in zip(("A", "B"), PRECISION_PAIRS[item], strict=True)}
    day = MultiAssetTradingDay(bots, seed=seed, n_steps=STEPS, market_params=params, audit=True).run()
    assert day["audit"]["cash_ticks"] == day["audit"]["pnl_ticks"] == 0
    assert not any(day["audit"]["positions"].values())
    path = Path(out) / "days" / kind / str(item) / f"{seed}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", compresslevel=1) as stream:
        json.dump(day, stream)
    result = {"seed": seed, "kind": kind, "item": item, "pnl": {n: v["pnl"] for n, v in day["bots"].items()}}
    if kind == "a2" or (kind == "reference" and item == "momentum"):
        result["symbol_pnl"] = symbol_pnl(day, "bot")
        assert abs(sum(result["symbol_pnl"].values()) - result["pnl"]["bot"]) < 1e-8
    result["rejected"] = {n: v["rejected"] for n, v in day["bots"].items()}
    return result


def corrected_interval(values, comparisons):
    rng = np.random.default_rng(0)
    values = np.asarray(values)
    means = values[rng.integers(0, len(values), size=(20000, len(values)))].mean(axis=1)
    alpha = 0.05 / comparisons
    return {
        "mean": float(values.mean()),
        "low": float(np.quantile(means, alpha / 2)),
        "high": float(np.quantile(means, 1 - alpha / 2)),
    }


def report(records, params):
    comparisons = (len(PUBLIC_TAKERS) + 1) * (len(params["symbols"]) + 1)
    checks = []
    for i, name in enumerate((*PUBLIC_TAKERS, "multi-asset momentum (review probe)")):
        kind, item = ("a2", i) if i < len(PUBLIC_TAKERS) else ("reference", "momentum")
        days = [r for r in records if r["kind"] == kind and r["item"] == item]
        if not days:
            continue
        for symbol in (*sorted(params["symbols"]), "total"):
            values = [r["pnl"]["bot"] if symbol == "total" else r["symbol_pnl"][symbol] for r in days]
            interval = corrected_interval(values, comparisons)
            checks.append({"strategy": name, "symbol": symbol, **interval, "passes": interval["low"] <= 0})
    precision = []
    for i, names in enumerate(PRECISION_PAIRS):
        differences = [r["pnl"]["A"] - r["pnl"]["B"] for r in records if r["kind"] == "precision" and r["item"] == i]
        if not differences:
            continue
        sd = statistics.stdev(differences)
        days = 50
        while 1.96 * sd / math.sqrt(days) > 10:
            days *= 2
        precision.append(
            {
                "pair": names,
                "difference": estimate(differences).__dict__,
                "selected_days": days,
                "half_width_by_days": {str(n): 1.96 * sd / math.sqrt(n) for n in (8, 50, 100, 200, 400)},
            }
        )
    refs = {}
    for name in ("momentum", "arbitrage"):
        values = [r["pnl"]["bot"] for r in records if r["kind"] == "reference" and r["item"] == name]
        if values:
            refs[name] = estimate(values).__dict__
    return {
        "a2_passed": all(row["passes"] for row in checks) if checks else None,
        "a2_comparisons": comparisons,
        "a2": checks,
        "references": refs,
        "precision": precision,
        "selected_days": max((row["selected_days"] for row in precision), default=None),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--params", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--days", type=int, default=DAYS)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--phase", choices=("all", "a2", "precision"), default="all")
    args = parser.parse_args()
    if args.days < 2 or args.jobs < 1:
        parser.error("Use at least two days and one worker")
    if (args.out / "records.jsonl").exists():
        parser.error("Validation output already exists; preserve it and use a new directory")
    params = json.loads(args.params.read_text())
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = {
        "params": params,
        "params_sha256": hashlib.sha256(args.params.read_bytes()).hexdigest(),
        "days": args.days,
        "steps": STEPS,
        "validation_seed": VALIDATION_SEED,
        "precision_seed": PRECISION_SEED,
        "phase": args.phase,
    }
    manifest_path = args.out / "manifest.json"
    if manifest_path.exists() and json.loads(manifest_path.read_text()) != manifest:
        raise SystemExit("Changed validation manifest: use a new output directory")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    tasks = []
    if args.phase in ("all", "a2"):
        tasks += [(params, VALIDATION_SEED + d, "a2", i, str(args.out)) for i in range(8) for d in range(args.days)]
        tasks += [
            (params, VALIDATION_SEED + d, "reference", n, str(args.out))
            for n in ("momentum", "arbitrage")
            for d in range(args.days)
        ]
    if args.phase in ("all", "precision"):
        tasks += [
            (params, PRECISION_SEED + d, "precision", i, str(args.out)) for i in range(3) for d in range(args.days)
        ]
    records = []
    with ProcessPoolExecutor(args.jobs) as pool, (args.out / "records.jsonl").open("w") as stream:
        for row in pool.map(simulate, tasks, chunksize=4):
            records.append(row)
            stream.write(json.dumps(row) + "\n")
            stream.flush()
            if len(records) % 50 == 0:
                print(f"{len(records)}/{len(tasks)} days", flush=True)
    result = report(records, params)
    (args.out / "scorecard.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"a2_passed": result["a2_passed"], "selected_days": result["selected_days"]}), flush=True)
    if result["a2_passed"] is False:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
