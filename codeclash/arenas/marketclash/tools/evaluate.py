"""Paired multi-day evaluation of MarketClash bots.

Runs the arena's trusted runner (runtime/run_market.py) over many trading days, in parallel chunks of
days, and reports each bot's mean daily PnL with a bootstrap confidence interval. All bots in a lineup
trade the same days, and lineups run with the same base seed face the same days as well, so bots can
be compared day by day (common random numbers).

Example, from the repository root:

    python codeclash/arenas/marketclash/tools/evaluate.py --days 200 \\
        --agent naive=codeclash/arenas/marketclash/baselines/naive_mm.py \\
        --agent inventory=codeclash/arenas/marketclash/baselines/inventory_mm.py
"""

import argparse
import itertools
import json
import math
import os
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from attribution import attribute  # noqa: E402

ARENA_DIR = Path(__file__).resolve().parents[1]
RUNTIME_DIR = ARENA_DIR / "runtime"
BASELINES_DIR = ARENA_DIR / "baselines"
MARKETS_DIR = ARENA_DIR / "markets"

EVAL_SEED = 1_000_000
"""Base seed of evaluation days. Tournament day seeds lie in [1e9, 2e9), so evaluation days never appear in
tournament logs."""
DEFAULT_JOBS = max(1, (os.cpu_count() or 2) // 2)
"""Each job runs the runner plus one process per bot; leave headroom so bots do not time out."""
CHUNK_DAYS = 10
BOT_FIELDS = ("pnl", "final_position", "max_drawdown", "orders", "rejected", "fills", "volume", "timeouts", "errors")


@dataclass(frozen=True)
class Scenario:
    steps: int = 1000
    background: str | None = None
    """Background spec for the runner; None uses the runner's default."""
    mark: str = "fundamental"
    decision_timeout: float = 0.5
    """Seconds per on_step call. Looser than the arena's 0.05 s: under parallel load a bot process is
    occasionally not scheduled in time, which says nothing about the bot and would add noise."""
    market_params: str | None = None
    """JSON overrides of the market model (see run_market.py --market-params); None is v1, the engine's defaults."""
    rng_mode: str | None = None
    evaluation_source_timeout: float | None = None
    """Original tournament timeout for provenance; evaluation uses decision_timeout (default 0.5s)."""
    attribution: bool = False
    """Also split each bot's daily PnL into spread, value and holding parts (attribution.py)."""


@dataclass(frozen=True)
class Estimate:
    mean: float
    sd: float
    n: int
    low: float
    high: float
    """95% percentile-bootstrap interval of the mean."""

    @property
    def significant(self) -> bool:
        return self.low > 0 or self.high < 0

    def __str__(self) -> str:
        return f"{self.mean:+.2f} [{self.low:+.2f}, {self.high:+.2f}]"


def market_json(name: str) -> str | None:
    """A market version's parameters as run_market.py's --market-params (markets/README.md); v1 is the default."""
    if name == "v1":
        return None
    return json.dumps(json.loads((MARKETS_DIR / f"{name}.json").read_text()), sort_keys=True)


def bootstrap_ci(values: list[float], *, level: float = 0.95, resamples: int = 2000, seed: int = 0):
    rng = random.Random(seed)
    means = sorted(statistics.fmean(rng.choices(values, k=len(values))) for _ in range(resamples))
    tail = (1 - level) / 2
    return means[int(tail * resamples)], means[math.ceil((1 - tail) * resamples) - 1]


def estimate(values: list[float]) -> Estimate:
    if not values:
        raise ValueError("no values")
    low, high = bootstrap_ci(values)
    sd = statistics.stdev(values) if len(values) > 1 else 0.0
    return Estimate(round(statistics.fmean(values), 4), round(sd, 4), len(values), round(low, 4), round(high, 4))


def paired(a: list[float], b: list[float]) -> Estimate:
    """Estimate of the mean of a - b over matched days."""
    return estimate([x - y for x, y in zip(a, b, strict=True)])


def days_needed(sd: float, effect: float, z: float = 1.96) -> int:
    """Days for a 95% interval of half-width `effect` when day-to-day differences have this sd."""
    return math.ceil((z * sd / effect) ** 2)


def series(days: list[dict], bot: str, field: str = "pnl") -> list[float]:
    return [day["bots"][bot][field] for day in days]


def _run_chunk(agents: dict[str, Path], seed: int, n_days: int, scenario: Scenario, workdir: Path) -> list[dict]:
    private = json.loads(scenario.market_params or "{}").get("engine_version") == "multi-v2"
    output_dir = workdir
    if private:
        # Each concurrent chunk gets its own copies: uid/chmod changes cannot race.
        workdir.mkdir(parents=True, exist_ok=True)
        workdir.parent.chmod(0o755)
        workdir.chmod(0o755)
        copied = {}
        for i, (name, path) in enumerate(agents.items()):
            target = workdir / "policies" / str(i)
            shutil.copytree(Path(path).parent, target, symlinks=True)
            copied[name] = target / Path(path).name
        agents = copied
        output_dir = workdir / "results"
    cmd = [sys.executable, "run_market.py", "--sims", str(n_days), "--seed", str(seed)]
    if private:
        cmd.append("--isolate-bots")
    cmd += [
        "--steps",
        str(scenario.steps),
        "--mark",
        scenario.mark,
        "--decision-timeout",
        str(scenario.decision_timeout),
    ]
    cmd += ["--output", str(output_dir / "results.json")]
    if scenario.background is not None:
        cmd += ["--background", scenario.background]
    cmd += ["--market-params", scenario.market_params or "{}"]  # explicit: the runner's own default is v2
    if scenario.rng_mode:
        cmd += ["--rng-mode", scenario.rng_mode]
    if scenario.attribution and "symbols" in json.loads(scenario.market_params or "{}"):
        raise ValueError("Multi-asset attribution is not implemented; evaluate with attribution=False")
    if scenario.attribution:
        cmd.append("--reveal-fundamental")
    for name, path in agents.items():
        cmd += ["--agent", f"{name}={path}"]
    proc = subprocess.run(cmd, cwd=RUNTIME_DIR, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"runner failed (seed {seed}): {proc.stderr[-2000:]}")
    days = []
    for i in range(n_days):
        log = json.loads((output_dir / "days" / f"day_{i}.json").read_text())
        bots = {name: {k: stats[k] for k in BOT_FIELDS} for name, stats in log["bots"].items()}
        if scenario.attribution:
            for name, stats in log["bots"].items():
                bots[name]["attribution"] = attribute(
                    log["prices"], log["fundamental"], stats["fill_log"], log["mark_price"]
                )
        days.append({"seed": log["seed"], "bots": bots, "background": log["background"]})
    return days


def run_lineup(
    agents: dict[str, str | Path],
    *,
    days: int,
    seed: int = EVAL_SEED,
    scenario: Scenario = Scenario(),
    jobs: int = DEFAULT_JOBS,
) -> list[dict]:
    """Simulate days seed .. seed + days - 1 with these bots; return one record per day, in order."""
    resolved = {name: Path(path).resolve() for name, path in agents.items()}
    starts = range(seed, seed + days, CHUNK_DAYS)
    with tempfile.TemporaryDirectory(prefix="marketclash-eval-") as tmp, ThreadPoolExecutor(jobs) as pool:
        futures = [
            pool.submit(
                _run_chunk, resolved, start, min(CHUNK_DAYS, seed + days - start), scenario, Path(tmp) / str(start)
            )
            for start in starts
        ]
        return [day for future in futures for day in future.result()]


def health(days: list[dict]) -> dict[str, int]:
    """Timeouts and errors summed over all bots and days; non-zero values make a comparison suspect."""
    return {key: sum(stats[key] for day in days for stats in day["bots"].values()) for key in ("timeouts", "errors")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agent", action="append", default=[], help="NAME=PATH to a bot (repeatable)")
    parser.add_argument("--days", type=int, default=100)
    parser.add_argument("--seed", type=int, default=EVAL_SEED)
    parser.add_argument("--steps", type=int, default=1000)
    parser.add_argument("--background", default=None)
    parser.add_argument("--mark", default="fundamental")
    parser.add_argument("--decision-timeout", type=float, default=Scenario.decision_timeout)
    parser.add_argument("--market", default="v2", help="Market version (markets/README.md), as in the arena")
    parser.add_argument("--jobs", type=int, default=DEFAULT_JOBS)
    parser.add_argument("--json", help="Write per-day records to this file")
    args = parser.parse_args(argv)

    agents = dict(value.split("=", 1) for value in args.agent)
    if not agents:
        parser.error("at least one --agent is required")
    scenario = Scenario(args.steps, args.background, args.mark, args.decision_timeout, market_json(args.market))
    days = run_lineup(agents, days=args.days, seed=args.seed, scenario=scenario, jobs=args.jobs)

    print(f"{args.days} days from seed {args.seed}, {asdict(scenario)}; health {health(days)}")
    print("mean daily PnL [95% CI]")
    for name in agents:
        print(f"  {name}: {estimate(series(days, name))}")
    for a, b in itertools.combinations(agents, 2):
        print(f"  {a} - {b}: {paired(series(days, a), series(days, b))}")
    if args.json:
        Path(args.json).write_text(json.dumps(days))
    return 0


if __name__ == "__main__":
    sys.exit(main())
