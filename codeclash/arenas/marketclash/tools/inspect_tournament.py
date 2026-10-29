"""Check and summarize a MarketClash tournament from its log directory.

Verifies what can be verified from the logs (seeds, submission validation, agent internet cut-off,
model providers, bot timeouts) and tabulates scores, agent cost and code changes per round. Works on
partial runs.

    python codeclash/arenas/marketclash/tools/inspect_tournament.py logs/c6/PvpTournament.MarketClash...
"""

import argparse
import collections
import json
import re
import sys
import tarfile
from pathlib import Path

ROUND_SEED_RANGE = (1_000_000_000, 2_000_000_000)


def _round_results(tournament: Path, round_num: int) -> dict | None:
    archive = tournament / "rounds" / f"round_{round_num}.tar.gz"
    if not archive.exists():
        return None
    with tarfile.open(archive) as tar:
        try:
            member = tar.extractfile(f"{round_num}/market_results.json")
        except KeyError:  # not simulated: a player's submission failed validation
            return None
        return json.load(member) if member else None


def _disabled_day_causes(tournament: Path, round_num: int) -> collections.Counter:
    """(player, cause) for each disabled bot-day. A slow start is infrastructure; anything else is the bot's."""
    causes = collections.Counter()
    with tarfile.open(tournament / "rounds" / f"round_{round_num}.tar.gz") as tar:
        for member in tar.getmembers():
            if not (member.isfile() and member.name.startswith(f"{round_num}/days/day_")):
                continue
            for player, bot in json.load(tar.extractfile(member))["bots"].items():
                if bot["disabled"]:
                    first = (bot["error_samples"] or ["unknown"])[0].splitlines()[0]
                    infra = "bot import exceeded" in first
                    error = re.search(r"\b(\w+(?:Error|Exception|Exit|Interrupt))\b", first)
                    causes[(player, "startup timeout" if infra else (error.group(1) if error else first[:40]))] += 1
    return causes


def _trajectory(tournament: Path, player: str, round_num: int) -> dict | None:
    path = tournament / "players" / player / f"{player}_r{round_num}.traj.json"
    if not path.exists():
        return None
    messages = json.loads(path.read_text())["messages"]
    responses = [
        m["extra"]["response"] for m in messages if m.get("role") == "assistant" and "response" in m.get("extra", {})
    ]
    usage = [r.get("usage", {}) for r in responses]
    return {
        "providers": collections.Counter(r.get("provider") for r in responses),
        "prompt_tokens": sum(u.get("prompt_tokens", 0) for u in usage),
        "cached_tokens": sum((u.get("prompt_tokens_details") or {}).get("cached_tokens", 0) for u in usage),
        "completion_tokens": sum(u.get("completion_tokens", 0) for u in usage),
        "cost": sum(u.get("cost", 0.0) for u in usage),
    }


def _changes(tournament: Path, player: str, round_num: int) -> dict | None:
    path = tournament / "players" / player / f"changes_r{round_num}.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    diff = data.get("incremental_diff", "")
    trader_diff = re.search(r"^diff --git a/trader\.py b/trader\.py$(.*?)(?=^diff --git |\Z)", diff, re.M | re.S)
    lines = trader_diff.group(1).splitlines() if trader_diff else []
    return {
        "files": len(data.get("modified_files", {})),
        "trader_added": sum(line.startswith("+") and not line.startswith("+++") for line in lines),
        "trader_removed": sum(line.startswith("-") and not line.startswith("---") for line in lines),
    }


def inspect(tournament: Path) -> tuple[list[str], bool]:
    metadata = json.loads((tournament / "metadata.json").read_text())
    log = (tournament / "everything.log").read_text()
    players = sorted(agent["name"] for agent in metadata["agents"])
    agent_stats = {agent["name"]: agent.get("agent_stats", {}) for agent in metadata["agents"]}
    planned_rounds = metadata["config"]["tournament"]["rounds"]
    round_stats = metadata.get("round_stats", {})
    rounds = sorted(int(r) for r in round_stats)
    edit_rounds = [r for r in rounds if r > 0]

    seeds = [int(s) for s in re.findall(r"Round seed: (\d+)", log)]
    validated = len(re.findall(r"passed submission validation", log))
    failed_validation = len(re.findall(r"failed submission validation|failed validation", log))
    internet_off = len(re.findall(r"Internet disabled for container", log))
    internet_failed = len(re.findall(r"FAILED to disable internet", log))

    # A submission that fails validation forfeits its round: the other player wins automatically, nothing is
    # simulated, and the round's scores are CodeClash's placeholders, not PnL.
    forfeits = {}
    for r in rounds:
        for p, stats in round_stats[str(r)].get("player_stats", {}).items():
            if stats.get("valid_submit") is False:
                forfeits[(r, p)] = (stats.get("invalid_reason") or "unknown").strip().splitlines()[-1]
    forfeited_rounds = {r for r, _ in forfeits}
    validation_timeouts = [k for k, reason in forfeits.items() if "validation exceeded" in reason]

    per_round = []
    timeouts = collections.Counter()
    disabled_days = collections.Counter()
    disable_causes = collections.Counter()
    providers = collections.Counter()
    tokens = collections.Counter()
    for r in rounds:
        results = _round_results(tournament, r)
        row = {"round": r, "winner": round_stats[str(r)].get("winner"), "scores": round_stats[str(r)].get("scores", {})}
        for p in players:
            stats = (results or {}).get("players", {}).get(p, {})
            timeouts[p] += stats.get("timeouts", 0)
            disabled_days[p] += stats.get("days_disabled", 0)
            row[p] = {"timeouts": stats.get("timeouts"), "days": len(stats.get("pnl_by_day", []))}
            if r > 0:
                traj = _trajectory(tournament, p, r) or {}
                providers.update(traj.get("providers", {}))
                for key in ("prompt_tokens", "cached_tokens", "completion_tokens", "cost"):
                    tokens[(p, key)] += traj.get(key, 0)
                row[p].update(agent_stats[p].get(str(r), {}), changes=_changes(tournament, p, r))
        if results and any(stats.get("days_disabled") for stats in results["players"].values()):
            disable_causes.update(_disabled_day_causes(tournament, r))
        per_round.append(row)

    sims = metadata["config"]["game"]["sims_per_round"]
    checks = [
        (
            f"rounds completed: {len(rounds)} of {planned_rounds + 1} (round 0 plus {planned_rounds})",
            len(rounds) == planned_rounds + 1,
        ),
        (
            f"round seeds are distinct, hashed from the tournament seed and in [1e9, 2e9): {seeds}",
            len(set(seeds)) == len(seeds) == len(rounds) - len(forfeited_rounds)  # a forfeited round draws none
            and all(ROUND_SEED_RANGE[0] <= s < ROUND_SEED_RANGE[1] for s in seeds)
            and "Tournament seed (host-side only)" in log,
        ),
        (
            f"every round with valid submissions played {sims} days for every player",
            all(row[p]["days"] == sims for row in per_round for p in players if row["round"] not in forfeited_rounds),
        ),
        (
            f"submissions validated: {validated} of {len(players) * len(rounds)}; failed: {failed_validation}, "
            f"of which validation timeouts: {len(validation_timeouts)}",
            validated + failed_validation == len(players) * len(rounds)
            and failed_validation == len(forfeits)
            and not validation_timeouts,
        ),
        (
            f"agent internet cut off: {internet_off} times for {len(players) * len(edit_rounds)} finished agent turns "
            f"(a turn in progress adds {len(players)}); failures: {internet_failed}",
            len(players) * len(edit_rounds) <= internet_off <= len(players) * (len(edit_rounds) + 1)
            and not internet_failed,
        ),
        (f"model providers: {dict(providers)}", len(providers) <= 1 and None not in providers),
        (
            f"no bot-day lost to a slow start: {sum(c for (_, cause), c in disable_causes.items() if cause == 'startup timeout')}",
            not any(cause == "startup timeout" for _, cause in disable_causes),
        ),
    ]
    ok = all(passed for _, passed in checks)

    lines = [f"# Tournament check: `{tournament.name}`", "", "## Checks", ""]
    lines += [f"- {'pass' if passed else '**FAIL**'}: {text}" for text, passed in checks]
    lines += [f"- info: rounds forfeited by an invalid submission (the bot's own error): {len(forfeits)}"]
    lines += [f"  - round {r}, {p}: {reason}" for (r, p), reason in sorted(forfeits.items())]
    lines += [f"- info: bot timeouts (0.05 s per step): {dict(timeouts)}"]
    lines += [f"- info: bot-days disabled (all causes): {dict(disabled_days)}"]
    lines += [
        f"  - {p}: {c} days, {cause}" for (p, cause), c in disable_causes.most_common() if cause != "startup timeout"
    ]
    lines += ["", "## Rounds", ""]
    header = "| Round | Winner | " + " | ".join(f"{p} score | {p} agent" for p in players) + " |"
    lines += [header, "|" + "---|" * (2 + 2 * len(players))]
    for row in per_round:
        cells = []
        for p in players:
            if row["round"] in forfeited_rounds:
                cells.append("forfeit" if (row["round"], p) in forfeits else "automatic win")
            else:
                cells.append(f"{row['scores'].get(p, '–')}")
            info = row[p]
            if row["round"] == 0:
                cells.append("starter code")
                continue
            ch = info.get("changes") or {}
            trader = (
                f"trader.py +{ch.get('trader_added', 0)}/-{ch.get('trader_removed', 0)}" if ch else "no changes file"
            )
            cells.append(
                f"{info.get('api_calls', '?')} calls, ${info.get('cost', 0):.3f}, {info.get('exit_status', '?')}; "
                f"{ch.get('files', 0)} files, {trader}; {info['timeouts']} timeouts"
            )
        lines.append(f"| {row['round']} | {row['winner']} | " + " | ".join(cells) + " |")
    lines += ["", "## Totals", ""]
    for p in players:
        prompt, cached = tokens[(p, "prompt_tokens")], tokens[(p, "cached_tokens")]
        wins = sum(row["winner"] == p for row in per_round)
        lines.append(
            f"- {p}: {wins} round wins; {prompt:,} prompt tokens ({cached / prompt:.0%} cached), "
            f"{tokens[(p, 'completion_tokens')]:,} completion tokens, ${tokens[(p, 'cost')]:.3f}"
            if prompt
            else f"- {p}: {wins} round wins"
        )
    total = sum(tokens[(p, "cost")] for p in players)
    lines.append(f"- total model cost reported by OpenRouter: ${total:.3f}")
    return lines, ok


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tournament", type=Path, help="Tournament log directory")
    parser.add_argument("--out", type=Path, help="Also write the report to this file")
    args = parser.parse_args(argv)
    lines, ok = inspect(args.tournament)
    text = "\n".join(lines) + "\n"
    print(text)
    if args.out:
        args.out.write_text(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
