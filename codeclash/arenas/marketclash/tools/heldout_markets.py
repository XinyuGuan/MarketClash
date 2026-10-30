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

Family v1 (DEVLOG 051), fixed before its first run: the same draws with v1's mechanisms instead of
v2's, so that v1 has a held-out family as v2 does. The fundamental reverts as in v1 (κ = 0.005, the
engine's default), and the market makers are v1's: they quote around the mid, without P1's belief,
so there is nothing to fit. Candidate i of the two families shares every drawn parameter. A v1
candidate is accepted if it passes every Tier A check that v1 passed on its validation block: A3,
A4, A5, A6 and A7; A1 and A2 are reported, since v1 itself fails them. It evaluates candidates 0–35,
as many as the v2 family, and lives in markets/heldout-v1/.

    python codeclash/arenas/marketclash/tools/heldout_markets.py --candidates 12 --out logs/heldout
    python codeclash/arenas/marketclash/tools/heldout_markets.py --start 12 --candidates 24 --out logs/heldout
    python codeclash/arenas/marketclash/tools/heldout_markets.py --family v1 --candidates 36 --out logs/heldout-v1
"""

import argparse
import json
import random
import subprocess
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
ARENA_DIR = TOOLS_DIR.parent
GENERATOR_SEED = "marketclash-heldout-v2"
AMENDED_FROM = 12
FAMILIES = {
    "v2": {"dir": "heldout", "kappa": 0.0, "fit_dealers": True, "required": ("A2", "A3", "A4", "A6", "A7")},
    "v1": {"dir": "heldout-v1", "kappa": 0.005, "fit_dealers": False, "required": ("A3", "A4", "A5", "A6", "A7")},
}


def draw(rng: random.Random, kappa: float = 0.0) -> dict:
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
        "kappa": kappa,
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
    parser.add_argument("--family", choices=sorted(FAMILIES), default="v2", help="Market whose mechanisms to keep")
    args = parser.parse_args(argv)
    family = FAMILIES[args.family]
    rng = random.Random(GENERATOR_SEED)
    heldout_dir = ARENA_DIR / "markets" / family["dir"]
    heldout_dir.mkdir(parents=True, exist_ok=True)
    summary_path = heldout_dir / "summary.json"
    earlier = json.loads(summary_path.read_text())["candidates"] if summary_path.exists() else []
    summary = [c for c in earlier if c["candidate"] < args.start]
    for i in range(args.start + args.candidates):
        candidate = draw(rng, kappa=family["kappa"])
        if i < args.start:
            continue
        work = args.out / f"candidate_{i:02d}"
        work.mkdir(parents=True, exist_ok=True)
        base = json.dumps(candidate["market_params"], sort_keys=True)
        fitted = work / "market_params.json"
        if family["fit_dealers"]:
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
        else:
            fitted.write_text(json.dumps(candidate["market_params"], indent=1))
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
        accepted = all(checks[k] for k in family["required"])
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
            (heldout_dir / f"candidate_{i:02d}.json").write_text(
                json.dumps({"background": candidate["background"], "market_params": params}, indent=1)
            )
        print(f"candidate {i:02d}: {'accepted' if accepted else 'rejected'} {checks}", flush=True)
    summary_path.write_text(
        json.dumps(
            {
                "generator_seed": GENERATOR_SEED,
                **({} if args.family == "v2" else {"family": args.family}),
                "required": family["required"],
                **({"amended_from": AMENDED_FROM} if family["fit_dealers"] else {}),
                "candidates": summary,
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
