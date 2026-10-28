"""Generate the held-out market configurations used to evaluate bots in markets they have not seen.

Agents develop their bots in the arena's market (v2). Their final evaluation also uses background
configurations they have never seen: variations around v2 drawn here. They live in
markets/heldout/, outside the runtime that becomes the agents' workspace.

Each candidate draws from the ranges below, which are design choices roughly ±50% around v1's
defaults, with v2's fundamental (κ = 0):
- the number of traders of each type;
- each type's behavioural parameters;
- the fundamental's volatility and jumps.

P1's market makers are re-fitted in each candidate, because P1 defines θ and ρ as the dealers'
rational response to the market they trade in (tools/fit_flow_learning.py).

A candidate is accepted if its development scorecard (tools/validate_market.py --dev) passes every
Tier A check that v2 passed on its validation block: A2, A3, A4, A6 and A7. A1 and A5 are reported,
since v2 itself fails them. Ranges, rule and seed were fixed in this file before the first run.

Amendment 1 (DEVLOG 036), fixed before candidate AMENDED_FROM was drawn: the dealer fit runs with
`--scan`, so a candidate whose bisection bracket fails only at its upper end is still fitted. Earlier
candidates keep the outcome recorded under the original rule. Candidates are one random stream, so
`--start` continues it where an earlier run stopped, and summary.json keeps the earlier entries.

    python codeclash/arenas/marketclash/tools/heldout_markets.py --candidates 12 --out logs/heldout
    python codeclash/arenas/marketclash/tools/heldout_markets.py --start 12 --candidates 24 --out logs/heldout
"""

import argparse
import json
import random
import subprocess
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
ARENA_DIR = TOOLS_DIR.parent
HELDOUT_DIR = ARENA_DIR / "markets" / "heldout"
GENERATOR_SEED = "marketclash-heldout-v2"
REQUIRED = ("A2", "A3", "A4", "A6", "A7")
AMENDED_FROM = 12


def draw(rng: random.Random) -> dict:
    """One candidate: a background specification and market parameters."""
    counts = {
        "noise": rng.randint(6, 14),
        "mm": rng.randint(1, 3),
        "momentum": rng.randint(1, 5),
        "fundamental": rng.randint(3, 7),
        "informed": rng.randint(1, 2),
    }

    def u(lo, hi):
        return round(rng.uniform(lo, hi), 3)

    traders = {
        "noise": {
            "rate": u(0.2, 0.4),
            "max_offset": rng.randint(12, 28),
            "max_qty": rng.randint(2, 4),
            "market_prob": u(0.05, 0.15),
        },
        "mm": {
            "half_spread": rng.randint(2, 6),
            "size": rng.randint(3, 8),
            "requote_every": rng.randint(3, 8),
            "skew": u(0.1, 0.3),
        },
        "momentum": {
            "window": rng.randint(10, 40),
            "threshold": rng.randint(5, 12),
            "rate": u(0.1, 0.3),
            "qty": rng.randint(1, 3),
        },
        "fundamental": {
            "noise_sd": u(20, 40),
            "margin": rng.randint(4, 8),
            "rate": u(0.1, 0.3),
            "qty": rng.randint(1, 3),
        },
        "informed": {"margin": rng.randint(6, 14), "rate": u(0.05, 0.15), "qty": rng.randint(2, 4)},
    }
    fundamental = {
        "kappa": 0.0,
        "sigma": u(1.5, 3.0),
        "jump_prob": round(rng.uniform(0.001, 0.004), 5),
        "jump_sd": u(40, 80),
    }
    return {
        "background": ",".join(f"{kind}={n}" for kind, n in counts.items()),
        "market_params": {"fundamental": fundamental, "traders": traders},
    }


def run(cmd: list[str]) -> None:
    subprocess.run([sys.executable, *cmd], check=False, capture_output=True, text=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", type=int, default=0, help="Index of the first candidate to evaluate")
    parser.add_argument("--candidates", type=int, default=12, help="Number of candidates to evaluate")
    parser.add_argument("--out", type=Path, required=True, help="Working directory for fits and scorecards")
    args = parser.parse_args(argv)
    rng = random.Random(GENERATOR_SEED)
    HELDOUT_DIR.mkdir(parents=True, exist_ok=True)
    summary_path = HELDOUT_DIR / "summary.json"
    earlier = json.loads(summary_path.read_text())["candidates"] if summary_path.exists() else []
    summary = [c for c in earlier if c["candidate"] < args.start]
    for i in range(args.start + args.candidates):
        candidate = draw(rng)
        if i < args.start:
            continue
        work = args.out / f"candidate_{i:02d}"
        work.mkdir(parents=True, exist_ok=True)
        base = json.dumps(candidate["market_params"], sort_keys=True)
        run(
            [
                str(TOOLS_DIR / "fit_flow_learning.py"),
                "--background",
                candidate["background"],
                "--market-params",
                base,
                "--out",
                str(work),
                *(["--scan"] if i >= AMENDED_FROM else []),
            ]
        )
        fitted = work / "market_params.json"
        if not fitted.exists():
            summary.append({"candidate": i, **candidate, "accepted": False, "reason": "dealer fit did not converge"})
            continue
        run(
            [
                str(TOOLS_DIR / "validate_market.py"),
                "--dev",
                "--label",
                f"held-out candidate {i:02d}",
                "--background",
                candidate["background"],
                "--market-params",
                f"@{fitted}",
                "--out",
                str(work),
            ]
        )
        card = json.loads((work / "scorecard.json").read_text())
        checks = {name.split()[0]: c["pass"] for name, c in card["tier_a"].items()}
        accepted = all(checks[k] for k in REQUIRED)
        params = json.loads(fitted.read_text())
        summary.append(
            {
                "candidate": i,
                "background": candidate["background"],
                "market_params": params,
                "checks": checks,
                "accepted": accepted,
            }
        )
        if accepted:
            (HELDOUT_DIR / f"candidate_{i:02d}.json").write_text(
                json.dumps({"background": candidate["background"], "market_params": params}, indent=1)
            )
        print(f"candidate {i:02d}: {'accepted' if accepted else 'rejected'} {checks}", flush=True)
    summary_path.write_text(
        json.dumps(
            {
                "generator_seed": GENERATOR_SEED,
                "required": REQUIRED,
                "amended_from": AMENDED_FROM,
                "candidates": summary,
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
