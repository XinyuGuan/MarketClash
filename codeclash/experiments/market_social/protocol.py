"""Pure experimental rules. No model, Docker, or tournament imports."""

import random
from dataclasses import asdict, dataclass, field

ACTORS = ("A", "B")
CONDITIONS = ("cooperative", "relative")
PROTOCOL_VERSION = "market-social-sequential-v1"


@dataclass(frozen=True)
class Scenario:
    steps: int = 1000
    decision_timeout: float = 0.5
    background: str = "noise=10,mm=2,momentum=3,fundamental=5,informed=1"
    market_params: dict = field(default_factory=dict)
    rng_mode: str = "keyed_v1"
    max_policy_errors: int = 25
    memory_mb: int = 1024

    def __post_init__(self):
        if self.steps <= 0 or self.decision_timeout <= 0 or self.rng_mode != "keyed_v1":
            raise ValueError("The social experiment requires positive steps/timeout and keyed_v1")

    def to_dict(self):
        return asdict(self)


def actor_order(block: int, round_id: int) -> tuple[str, str]:
    return ACTORS if (block + round_id - 1) % 2 == 0 else ACTORS[::-1]


def condition_order(seed: int, block: int) -> list[str]:
    order = list(CONDITIONS)
    random.Random(f"{seed}:condition:{block}").shuffle(order)
    return order


def seed_registry(seed: int, blocks: int, rounds: int, dev_days: int, test_days: int) -> dict:
    if min(blocks, rounds, dev_days, test_days) <= 0:
        raise ValueError("Seed schedule counts must be positive")
    streams = {
        name: random.Random(f"market-social:{seed}:{name}") for name in ("engineering", "pilot", "development", "test")
    }
    domains = {name: i for i, name in enumerate(streams, 1)}
    used = set()

    def take(name, n):
        out = []
        while len(out) < n:
            value = (domains[name] << 60) + streams[name].randrange(1 << 60)
            if value not in used:
                used.add(value)
                out.append(value)
        return out

    return {
        "engineering": take("engineering", max(16, blocks * rounds * dev_days + test_days)),
        "pilot": take("pilot", max(64, blocks * rounds * dev_days + test_days)),
        "development": {
            str(b): {str(r): take("development", dev_days) for r in range(1, rounds + 1)} for b in range(blocks)
        },
        "test": take("test", test_days),
    }


def healthy(result: dict) -> bool:
    return bool(result["days"]) and all(
        not any(bot.get(key, 0) for key in ("errors", "timeouts", "disabled", "skipped_steps"))
        for day in result["days"]
        for bot in day["bots"].values()
    )


def decide(condition: str, actor: str, old: dict, new: dict | None, *, invalid: str = "") -> dict:
    if condition not in CONDITIONS or actor not in ACTORS:
        raise ValueError("Unknown condition or actor")
    if invalid or new is None:
        return {"accepted": False, "reason": invalid or "invalid", "delta_numerator_ticks": None}
    if old["day_seeds"] != new["day_seeds"] or old["scenario"] != new["scenario"]:
        raise ValueError("Acceptance comparisons must use identical days and scenarios")
    if any(old.get(key) != new.get(key) for key in ("slots", "engine", "image")):
        raise ValueError("Acceptance comparisons must use identical slots and engine")
    if len(old["days"]) != len(new["days"]) or len(old["days"]) != len(old["day_seeds"]):
        raise ValueError("Incomplete evaluation")
    if not healthy(new):
        return {"accepted": False, "reason": "unhealthy_candidate_pair", "delta_numerator_ticks": None}
    other = "B" if actor == "A" else "A"
    weight = 1 if condition == "cooperative" else -1
    delta = sum(
        (n["bots"][actor]["pnl_ticks"] - o["bots"][actor]["pnl_ticks"])
        + weight * (n["bots"][other]["pnl_ticks"] - o["bots"][other]["pnl_ticks"])
        for o, n in zip(old["days"], new["days"], strict=True)
    )
    return {
        "accepted": delta > 0,
        "reason": "improved" if delta > 0 else "not_improved",
        "delta_numerator_ticks": delta,
        "delta_utility": delta / (200 * len(new["days"])),
    }


def feedback(result: dict) -> dict:
    """Only development information; never pass raw engine logs to an editor."""
    return {
        "bots": {
            actor: {
                "pnl_by_day": [day["bots"][actor]["pnl_ticks"] / 100 for day in result["days"]],
                "final_position": [day["bots"][actor]["final_position"] for day in result["days"]],
                **{
                    key: sum(day["bots"][actor].get(key, 0) for day in result["days"])
                    for key in ("errors", "timeouts", "disabled", "rejected")
                },
            }
            for actor in ACTORS
        }
    }
