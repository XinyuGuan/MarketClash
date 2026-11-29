"""Frozen inputs, identity assignments and allow-listed feedback; no model dependencies."""

import hashlib
import json
import random
import statistics
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def day_schedule(secret: str, round_num: int, days: int, agents: int, *, excluded_seeds=()) -> list[dict]:
    """Two permutations per seed; exactly balanced across positions for K=4, days=32.

    p0..pK are stable PROGRAM identities; seat0..seatK are engine RNG identities.
    A seat rotation is applied across seeds, never just a change of argv order.
    """
    out = []
    seen = set()
    for d in range(days):
        seed = (
            1_000_000_000
            + int.from_bytes(hashlib.sha256(f"{secret}:development:{round_num}:{d}".encode()).digest()[:8], "big")
            % 1_000_000_000
        )
        while seed in excluded_seeds or seed in seen:
            seed = 1_000_000_000 + (seed + 1 - 1_000_000_000) % 1_000_000_000
        seen.add(seed)
        for seat_pass in range(2):
            order = [(i + d + seat_pass) % agents for i in range(agents)]
            out.append(
                {
                    "day": d,
                    "seat_pass": seat_pass,
                    "seed": seed,
                    "bindings": {f"seat{i}": f"p{p}" for i, p in enumerate(order)},
                }
            )
    return out


OWN_FIELDS = (
    "pnl",
    "final_position",
    "orders",
    "rejected",
    "fills",
    "volume",
    "conversions",
    "conversion_fees",
    "stp_intercepts",
    "decisions",
    "timeouts",
    "skipped_steps",
    "errors",
    "disabled",
    "error_samples",
    "reject_samples",
    "fill_log",
)
# Equity curves and drawdown use hidden within-day valuation: deliberately excluded.


def project_day(raw: dict, binding: dict, actor: str, day: int, seat_pass: int) -> dict:
    seat = next(s for s, a in binding.items() if a == actor)
    own = raw["bots"][seat]
    return {
        "day": day,
        "seat_pass": seat_pass,
        "n_steps": raw["n_steps"],
        "scores": {a: raw["bots"][s]["pnl"] for s, a in binding.items()},
        "own": {k: own[k] for k in OWN_FIELDS if k in own},
        "conversions": [
            {k: v for k, v in event.items() if k != "participant"}
            for event in raw.get("conversions", [])
            if event.get("participant") == seat
        ],
        "rejects": [
            {k: v for k, v in event.items() if k != "participant"}
            for event in raw.get("rejects", [])
            if event.get("participant") == seat
        ],
    }


def public_day(raw: dict) -> dict:
    return {k: raw[k] for k in ("n_steps", "prices", "trades")}


def paired_scores(records: list[dict]) -> dict:
    groups = {}
    for record in records:
        for actor, pnl in record["scores"].items():
            groups.setdefault(actor, {}).setdefault(record["day"], []).append(pnl)
    result = {}
    for actor, days in groups.items():
        if any(len(values) != 2 for values in days.values()):
            raise ValueError("Each seed must have exactly two seat assignments")
        values = [statistics.fmean(days[d]) for d in sorted(days)]
        result[actor] = {
            "mean_pnl": statistics.fmean(values),
            "pnl_by_day": values,
            "standard_error": statistics.stdev(values) / len(values) ** 0.5 if len(values) > 1 else 0,
        }
    return result


def jobs(design: dict) -> list[dict]:
    grid = design["budget_grid"]
    result = []
    # Interleave cells within each repeat, avoiding a calendar-time block per condition.
    for repeat in range(grid["repeats_per_condition"]):
        cells = list(grid["conditions"])
        random.Random(f"market-generalization-schedule-v1:{repeat}").shuffle(cells)
        if repeat == 0:
            cells.sort(key=lambda c: (c["rounds"], c["step_limit"]) != (5, 15))
        for cell in cells:
            result.append({**cell, "repeat": repeat, "run_id": f"{cell['id']}-rep{repeat:02d}"})
    return result


def read_json(path):
    return json.loads(Path(path).read_text())
