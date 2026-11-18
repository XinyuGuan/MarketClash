"""Engineering scorecard: snapshot opportunities, real cycles, accounting and baseline returns.

No LLM calls. Criteria are documented in marketclash/doc/multi-asset-validation-v1.md.
"""

import argparse
import json
import sys
from pathlib import Path

from evaluate import estimate

ARENA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ARENA / "runtime"))
sys.path.insert(0, str(ARENA / "multi_baselines"))

import run_market  # noqa: E402
from multi_asset_strategy import opportunities  # noqa: E402


def completed_cycles(day, name):
    """Count conversion-containing excursions from zero inventory back to zero, at step boundaries."""
    positions = dict.fromkeys(day["mark_price"], 0)
    events = {}
    for s, fills in day["bots"][name]["fill_log"].items():
        for step, side, _, qty in fills:
            events.setdefault(step, []).append(({s: qty if side == "buy" else -qty}, False))
    for c in day["conversions"]:
        if c["participant"] == name:
            events.setdefault(c["step"], []).append((c["positions_delta"], True))
    converted, cycles = False, 0
    for step in sorted(events):
        for delta, conversion in events[step]:
            converted |= conversion
            for s, qty in delta.items():
                positions[s] += qty
        if not any(positions.values()) and converted:
            cycles += 1
            converted = False
    return cycles


def scorecard(days):
    opportunities = [row["best"] for d in days for row in d["opportunities"] if row["best"]]
    returns = {n: [d["bots"][n]["pnl"] for d in days] for n in days[0]["bots"]}
    return {
        "days": len(days),
        "steps_with_opportunity": len(opportunities),
        "max_snapshot_quantity": max((o["qty"] for o in opportunities), default=0),
        "opportunity_note": "Per-step capacities are not summed; the same liquidity may persist across steps.",
        "accounting_ok": all(
            d["audit"]["cash_ticks"] == d["audit"]["pnl_ticks"] == 0 and not any(d["audit"]["positions"].values())
            for d in days
        ),
        "bots": {
            n: {
                "pnl": estimate(values).__dict__,
                "errors": sum(d["bots"][n]["errors"] for d in days),
                "timeouts": sum(d["bots"][n]["timeouts"] for d in days),
                "rejected": sum(d["bots"][n]["rejected"] for d in days),
                "conversion_requests": sum(d["bots"][n]["conversions"] for d in days),
                "flat_inventory_cycles": sum(completed_cycles(d, n) for d in days),
            }
            for n, values in returns.items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--market", choices=("multi-pair-v1", "multi-basket-v1", "multi-pair-v2", "multi-basket-v2"), required=True
    )
    parser.add_argument("--days", type=int, default=8)
    parser.add_argument("--steps", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=5_000_000)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cmd = [
        "--sims",
        str(args.days),
        "--steps",
        str(args.steps),
        "--seed",
        str(args.seed),
        "--decision-timeout",
        "0.5",
        "--audit",
        "--market-params",
        f"@{ARENA / 'markets' / (args.market + '.json')}",
        "--output",
        str(args.out / "results.json"),
    ]
    for name in ("idle", "market_maker", "arbitrage", "momentum"):
        cmd.extend(["--agent", f"{name}={ARENA / 'multi_baselines' / (name + '.py')}"])
    run_market.main(cmd, opportunity_probe=opportunities)
    days = [json.loads((args.out / "days" / f"day_{i}.json").read_text()) for i in range(args.days)]
    report = scorecard(days)
    report["market"] = args.market
    (args.out / "scorecard.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    if not report["accounting_ok"] or any(b["errors"] or b["timeouts"] for b in report["bots"].values()):
        raise SystemExit("Engineering checks failed")


if __name__ == "__main__":
    main()
