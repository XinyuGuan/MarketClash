"""Explain a head-to-head result: how two bots trade together and alone, step by step.

Runs the bots together and each one alone on the same days, and measures for every bot: how often its
quote is at the best price, its fills and volume, the spread it earns per share against the previous
mid, the markout (how the mid moves against it in the 10 steps after a fill), and whom it trades with.

Bots are agent-written, so this runs inside the arena image without network:

    python codeclash/arenas/marketclash/tools/matchup.py --runtime logs/c6/progress/base \\
        --bot new=logs/c6/progress/versions/deepseek-v4-flash/r14/trader.py \\
        --bot old=logs/c6/progress/versions/deepseek-v4-flash/r8/trader.py --days 20 --out logs/c6/matchup
"""

import argparse
import collections
import json
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

IMAGE = "codeclash/marketclash"
MARKOUT_STEPS = 10
SEED = 1_000_000  # the evaluation seeds used by tools/progress.py


def _kind(name: str, bots: set[str]) -> str:
    return name if name in bots else re.sub(r"\d+$", "", name)


def play(bots: dict[str, str], seed: int, days: int) -> list[dict]:
    """In the container: run the day with instrumentation and return per-day, per-bot statistics."""
    from market.sandbox import PolicyController
    from market.simulation import TradingDay

    class InstrumentedDay(TradingDay):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.fills: list[tuple] = []
            self.touch: dict[str, list[int]] = {name: [] for name in self.bots}

        def _settle(self, fill):
            self.fills.append((self.step, fill.price, fill.qty, fill.buyer, fill.seller, fill.aggressor))
            super()._settle(fill)

        def reference(self):
            if len(self.touch[next(iter(self.bots))]) == self.step:  # first call of the step: record quotes
                bid, ask = self.book.best_bid(), self.book.best_ask()
                for name in self.bots:
                    prices = {(o.side, o.price) for o in self.book.open_orders(name)}
                    self.touch[name].append(int(("buy", bid) in prices or ("sell", ask) in prices))
            return super().reference()

    out = []
    for day in range(days):
        controllers = {
            name: PolicyController(name, path, seed=seed + day, timeout=0.5, max_errors=25, uid=60_000 + i)
            for i, (name, path) in enumerate(sorted(bots.items()))
        }
        try:
            sim = InstrumentedDay(controllers, seed=seed + day, n_steps=1000)
            log = sim.run()
        finally:
            for c in controllers.values():
                c.close()
        mids = [None if b is None or a is None else (a + b) / 2 for b, a, _ in log["prices"]]
        for i in range(1, len(mids)):
            mids[i] = mids[i - 1] if mids[i] is None else mids[i]
        stats = {}
        for name in bots:
            edge, markout, passive, volume = [], [], 0, 0
            counterparties = collections.Counter()
            for step, price, qty, buyer, seller, aggressor in sim.fills:
                if name not in (buyer, seller):
                    continue
                sign = 1 if buyer == name else -1
                before = mids[step - 1] if step > 0 and mids[step - 1] is not None else price
                after = mids[min(step + MARKOUT_STEPS, len(mids) - 1)] or price
                edge += [sign * (before - price)] * qty
                markout += [sign * (after - before)] * qty
                passive += qty if aggressor != ("buy" if sign == 1 else "sell") else 0
                volume += qty
                counterparties[_kind(seller if sign == 1 else buyer, set(bots))] += qty
            stats[name] = {
                "pnl": log["bots"][name]["pnl"],
                "at_touch": statistics.fmean(sim.touch[name]),
                "volume": volume,
                "passive_share": passive / volume if volume else 0.0,
                "edge_per_share": statistics.fmean(edge) if edge else 0.0,
                "markout_per_share": statistics.fmean(markout) if markout else 0.0,
                "counterparties": dict(counterparties),
                "errors": log["bots"][name]["errors"],
            }
        out.append(stats)
    return out


def summarize(days: list[dict], name: str) -> dict:
    keys = ("pnl", "at_touch", "volume", "passive_share", "edge_per_share", "markout_per_share", "errors")
    summary = {k: round(statistics.fmean(d[name][k] for d in days), 3) for k in keys}
    total = collections.Counter()
    for d in days:
        total.update(d[name]["counterparties"])
    volume = sum(total.values()) or 1
    summary["counterparties"] = {k: round(v / volume, 3) for k, v in total.most_common()}
    return summary


def worker(spec: Path) -> None:
    job = json.loads(spec.read_text())
    sys.path.insert(0, "/runtime")
    results = {}
    for label, bots in job["lineups"].items():
        results[label] = play(bots, job["seed"], job["days"])
        print(f"done: {label}", flush=True)
    (spec.parent / "matchup_raw.json").write_text(json.dumps(results))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runtime", type=Path, help="Runtime directory (the engine version to use)")
    parser.add_argument("--bot", action="append", default=[], help="NAME=PATH (exactly two)")
    parser.add_argument("--days", type=int, default=20)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.worker:
        worker(args.worker)
        return 0
    bots = dict(b.split("=", 1) for b in args.bot)
    if len(bots) != 2:
        parser.error("exactly two --bot NAME=PATH are required")
    out = args.out.resolve()
    if out.exists():
        shutil.rmtree(out)
    for name, path in bots.items():  # each bot gets a writable copy of its directory
        shutil.copytree(Path(path).parent, out / "bots" / name)
    paths = {name: f"/out/bots/{name}/trader.py" for name in bots}
    a, b = sorted(bots)
    lineups = {"together": paths, f"{a} alone": {a: paths[a]}, f"{b} alone": {b: paths[b]}}
    (out / "job.json").write_text(json.dumps({"lineups": lineups, "seed": args.seed, "days": args.days}))
    subprocess.run(
        [
            "docker", "run", "--rm", "--network", "none",
            "-v", f"{args.runtime.resolve()}:/runtime:ro",
            "-v", f"{Path(__file__).resolve()}:/matchup.py:ro",
            "-v", f"{out}:/out", "-w", "/runtime",
            IMAGE, "sh", "-c", "chmod -R a+rwX /out/bots && python /matchup.py --worker /out/job.json",
        ],
        check=True,
    )  # fmt: skip
    raw = json.loads((out / "matchup_raw.json").read_text())
    report = {label: {name: summarize(days, name) for name in days[0]} for label, days in raw.items()}
    (out / "matchup.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
