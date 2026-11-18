"""Progress evaluation of a MarketClash tournament: static, progress and versus-opponent scores.

Rebuilds the codebase each player traded with in every round from the tournament logs, merges rounds
whose bot code did not change, and scores the distinct versions on held-out evaluation days:

- static: each version alone with the background traders (absolute performance);
- progress: each version head-to-head against every earlier version of the same player;
- versus opponent: each version against the opponent's final version;
- control: two copies of one unchanged version, which should score zero (proposal validation (d)).

Versions are scored in the market the tournament was played in, as round 0's results record it. C6's
rounds record no market parameters, so it is scored with the engine's defaults (v1), as before.

Bots are agent-written code, so they run inside the arena's Docker image with networking disabled.

    python codeclash/arenas/marketclash/tools/progress.py logs/c6/PvpTournament.MarketClash... \\
        --out logs/c6/progress
"""

import argparse
import ast
import hashlib
import io
import itertools
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tarfile
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))

from evaluate import EVAL_SEED, Estimate, Scenario, estimate, market_json, paired, run_lineup, series  # noqa: E402
from market.background import DEFAULT_BACKGROUND  # noqa: E402
from multi_asset_spec import MULTI_IMAGE, image_for_params  # noqa: E402

ARENA_DIR = Path(__file__).resolve().parents[1]
IMAGE = "codeclash/marketclash"
STATIC_DAYS = 200
PAIR_DAYS = 50
OPPONENT_DAYS = 100
CONTAINER_JOBS = 4


# --- Rebuilding versions (host) ---


def _local_modules(directory: Path, source: Path, seen: set[Path]) -> None:
    """Add `source` and the local modules it imports, transitively, to `seen`."""
    if source in seen or not source.is_file():
        return
    seen.add(source)
    try:
        tree = ast.parse(source.read_text())
    except SyntaxError:
        return
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module, *(f"{node.module}.{alias.name}" for alias in node.names)]
        for name in names:
            parts = name.split(".")
            for candidate in (directory.joinpath(*parts).with_suffix(".py"), directory.joinpath(*parts, "__init__.py")):
                _local_modules(directory, candidate, seen)


def bot_fingerprint(directory: Path) -> str:
    """Hash of trader.py and every local module it imports: rounds with equal hashes trade identically."""
    files: set[Path] = set()
    _local_modules(directory, directory / "trader.py", files)
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(str(path.relative_to(directory)).encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()[:12]


def rebuild_versions(tournament: Path, out: Path) -> list[dict]:
    """Recreate every player's codebase for every round under out/versions/<player>/r<round>."""
    manifest = (tournament.parent / "run_manifest.txt").read_text()
    commit = re.search(r"^commit: (\w+)", manifest, re.M).group(1)
    metadata = json.loads((tournament / "metadata.json").read_text())
    players = sorted(agent["name"] for agent in metadata["agents"])
    rounds = sorted(int(r) for r in metadata["round_stats"])

    base = out / "base"
    if not base.exists():
        archive = subprocess.run(
            ["git", "archive", commit, "codeclash/arenas/marketclash/runtime"],
            cwd=ARENA_DIR.parents[2],  # repository root (host side only)
            capture_output=True,
            check=True,
        ).stdout
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(out / "archive", filter="data")
        shutil.move(out / "archive" / "codeclash/arenas/marketclash/runtime", base)
        shutil.rmtree(out / "archive")
    # Also complete configuration after an interrupted reconstruction left a base directory.
    # The archive has the default market's file; the arena commits the tournament's before any turn.
    configure_starting_workspace(base, tournament)

    versions = []
    for player in players:
        for r in rounds:
            directory = out / "versions" / player / f"r{r}"
            if not directory.exists():
                shutil.copytree(base, directory)
                if r > 0:
                    changes = json.loads((tournament / "players" / player / f"changes_r{r}.json").read_text())
                    if changes["full_diff"].strip():
                        # Inside an enclosing repository, `git apply` silently skips paths outside the current
                        # directory; the ceiling keeps git from finding that repository.
                        subprocess.run(
                            ["git", "apply", "--whitespace=nowarn", "-"],
                            input=changes["full_diff"].encode(),
                            cwd=directory,
                            env={**os.environ, "GIT_CEILING_DIRECTORIES": str(directory.parent.resolve())},
                            check=True,
                        )
                    recorded = changes["modified_files"].get("trader.py")
                    if recorded is not None and recorded != (directory / "trader.py").read_text():
                        raise RuntimeError(f"rebuilt trader.py of {player} round {r} does not match the log")
            versions.append({"player": player, "round": r, "fingerprint": bot_fingerprint(directory)})
    return versions


def configure_starting_workspace(base: Path, tournament: Path):
    if (base / "market_params.json").exists():
        params = starting_market_file(tournament)
        (base / "market_params.json").write_text(params)
        if "symbols" in json.loads(params):
            for name in ("README.md", "trader.py"):
                shutil.copyfile(base / "multi" / name, base / name)


def round0_config(tournament: Path) -> dict:
    """The runner's config in round 0's results, which records the market played."""
    with tarfile.open(tournament / "rounds" / "round_0.tar.gz") as tar:
        member = next(m for m in tar.getmembers() if m.isfile() and Path(m.name).name == "market_results.json")
        return json.load(tar.extractfile(member))["config"]


def starting_market_file(tournament: Path) -> str:
    """The workspace's market_params.json at the start: the tournament's market (marketclash.market_file)."""
    return json.dumps(round0_config(tournament).get("market_params") or {}, indent=1, sort_keys=True) + "\n"


def tournament_market(tournament: Path, *, decision_timeout: float = 0.5) -> tuple[str, dict] | None:
    """Preserve market semantics; keep the established, separately configured evaluation timeout."""
    config = round0_config(tournament)
    params = config.get("market_params") or {}
    text = json.dumps(params, sort_keys=True) if params else None
    scenario = Scenario(
        background=config["background"],
        market_params=text,
        steps=config.get("steps", 1000),
        mark=config.get("mark", "fundamental"),
        decision_timeout=decision_timeout,
        rng_mode=config.get("rng_mode"),
        evaluation_source_timeout=config.get("decision_timeout"),
    )
    # Keep historical default-v1 job identities. The original config remains in round 0.
    if (
        not params
        and config["background"] == DEFAULT_BACKGROUND
        and scenario.steps == 1000
        and scenario.mark == "fundamental"
        and decision_timeout == 0.5
        and scenario.rng_mode in (None, "legacy")
    ):
        return None
    label = "v2" if text == market_json("v2") and config["background"] == DEFAULT_BACKGROUND else "tournament"
    return label, asdict(scenario)


def plan_jobs(versions: list[dict], market: tuple[str, dict] | None = None) -> list[dict]:
    """Lineups to run. Static runs share one bot name, so the background faces identical random streams.

    `market` (from tournament_market) adds a scenario to every job; None runs the default scenario (v1).
    """
    players = sorted({v["player"] for v in versions})
    distinct = {p: [] for p in players}
    for v in versions:
        if v["fingerprint"] not in {d["fingerprint"] for d in distinct[v["player"]]}:
            distinct[v["player"]].append(v)
    path = lambda v: f"versions/{v['player']}/r{v['round']}/trader.py"  # noqa: E731
    jobs = []
    for p in players:
        for v in distinct[p]:
            jobs.append(
                {"kind": "static", "player": p, "round": v["round"], "days": STATIC_DAYS, "agents": {"bot": path(v)}}
            )
        for old, new in itertools.combinations(distinct[p], 2):
            jobs.append(
                {
                    "kind": "progress",
                    "player": p,
                    "round": new["round"],
                    "versus": old["round"],
                    "days": PAIR_DAYS,
                    "agents": {"new": path(new), "old": path(old)},
                }
            )
        opponent = next(q for q in players if q != p)
        final = distinct[opponent][-1]
        for v in distinct[p]:
            jobs.append(
                {
                    "kind": "opponent",
                    "player": p,
                    "round": v["round"],
                    "versus": final["round"],
                    "days": OPPONENT_DAYS,
                    "agents": {"bot": path(v), "opponent": path(final)},
                }
            )
        # Proposal validation (d): an unchanged bot scores zero against itself. Use two rounds with equal code.
        same = [v for v in versions if v["player"] == p and v["fingerprint"] == distinct[p][-1]["fingerprint"]]
        if len(same) >= 2:
            jobs.append(
                {
                    "kind": "control",
                    "player": p,
                    "round": same[-1]["round"],
                    "versus": same[0]["round"],
                    "days": PAIR_DAYS,
                    "agents": {"new": path(same[-1]), "old": path(same[0])},
                }
            )
    if market is not None:
        for job in jobs:
            job["market"], job["scenario"] = market
    return jobs


def run_in_docker(out: Path, jobs: int = CONTAINER_JOBS) -> None:
    planned = json.loads((out / "jobs.json").read_text())
    params = [json.loads(j.get("scenario", {}).get("market_params") or "{}") for j in planned]
    images = {image_for_params(p) if "symbols" in p else IMAGE for p in params}
    if len(images) != 1:
        raise ValueError("Evaluate different engine images in separate output directories")
    image = images.pop()
    # New multi-asset evaluations keep trusted tools/references below /root. Policies
    # receive only their own source tree and the clean simulator from the image.
    private_tools = image == MULTI_IMAGE
    mount = "/root/marketclash" if private_tools else "/mc"
    output_mount = "/root/evaluation" if private_tools else "/out"
    cmd = [
        "docker",
        "run",
        "--rm",
        "--network",
        "none",
        "-v",
        f"{ARENA_DIR}:{mount}:ro",
        "-v",
        f"{out.resolve()}:{output_mount}",
        image,
        "python",
        f"{mount}/tools/progress.py",
        "--worker",
        output_mount,
        "--jobs",
        str(jobs),
    ]
    if private_tools:
        cmd += ["--runtime", "/workspace"]
    subprocess.run(cmd, check=True)


# --- Worker (inside the container) ---


def worker(out: Path, n_jobs: int = CONTAINER_JOBS, runtime: Path | None = None) -> None:
    """Run every planned lineup that has no result yet; results are saved after each lineup.

    A job may name a market (`scenario`: Scenario fields, `market`: its label) and a base `seed`;
    without them it runs the default scenario on the evaluation seeds.
    """
    if runtime is not None:
        import evaluate

        evaluate.RUNTIME_DIR = runtime
    sandbox = Path("/root/versions" if runtime is not None else "/tmp/versions")
    if not sandbox.exists():
        shutil.copytree(out / "versions", sandbox)
        subprocess.run(["chmod", "-R", "a+rwX", str(sandbox)], check=True)
    jobs = json.loads((out / "jobs.json").read_text())
    results_path = out / "results.json"
    results = json.loads(results_path.read_text()) if results_path.exists() else {}
    for i, job in enumerate(jobs):
        key = json.dumps(
            {k: job[k] for k in ("kind", "player", "round", "versus", "market") if k in job}, sort_keys=True
        )
        if key in results:
            continue
        agents = {name: str(sandbox.parent / rel) for name, rel in job["agents"].items()}
        scenario = Scenario(**job.get("scenario", {}))
        records = run_lineup(agents, days=job["days"], seed=job.get("seed", EVAL_SEED), scenario=scenario, jobs=n_jobs)
        results[key] = {"job": job, "days": records}
        results_path.write_text(json.dumps(results))
        print(f"[{i + 1}/{len(jobs)}] {key}", flush=True)


# --- Report (host) ---


def _fmt(est: Estimate) -> str:
    mark = "" if est.significant else " (n.s.)"
    return f"{est}{mark}"


def report(out: Path, versions: list[dict], tournament: Path) -> str:
    results = [entry for entry in json.loads((out / "results.json").read_text()).values()]
    metadata = json.loads((tournament / "metadata.json").read_text())
    round_scores = {int(r): s["scores"] for r, s in metadata["round_stats"].items()}
    # A round with an invalid submission is forfeited: nothing is simulated, and its scores are CodeClash's
    # placeholders (0 and an automatic win), not PnL. Such rounds get no tournament score here.
    forfeited = {
        int(r): {q for q, st in s.get("player_stats", {}).items() if st.get("valid_submit") is False}
        for r, s in metadata["round_stats"].items()
    }
    forfeited = {r: qs for r, qs in forfeited.items() if qs}
    players = sorted({v["player"] for v in versions})
    by_kind = lambda kind, p: [e for e in results if e["job"]["kind"] == kind and e["job"]["player"] == p]  # noqa: E731
    health = {
        key: sum(stats[key] for e in results for day in e["days"] for stats in day["bots"].values())
        for key in ("timeouts", "errors")
    }
    lines = [
        "# Progress Evaluation",
        "",
        f"Tournament `{tournament.name}`. Every distinct bot version was rebuilt from the logs and scored "
        f"inside the arena image without network, in the tournament's market "
        f"({results[0]['job'].get('market', 'v1')}), on held-out days from seed {EVAL_SEED}: static runs "
        f"{STATIC_DAYS} days, head-to-head pairs {PAIR_DAYS} days, versus the opponent's final version "
        f"{OPPONENT_DAYS} days. Values are mean daily PnL in dollars with 95% bootstrap intervals; "
        '"n.s." marks intervals that include zero.',
        "",
        f"Bot timeouts/errors over all evaluation runs: {health} (bots' own exceptions count as errors).",
    ]
    data: dict = {"players": {}}
    for p in players:
        rounds = [v for v in versions if v["player"] == p]
        static = {e["job"]["round"]: e for e in by_kind("static", p)}
        distinct_rounds = sorted(static)
        fingerprint = {v["round"]: v["fingerprint"] for v in rounds}
        version_of = {
            v["round"]: next(r for r in distinct_rounds if fingerprint[r] == v["fingerprint"]) for v in rounds
        }
        base = series(static[0]["days"], "bot")
        opponent = {e["job"]["round"]: e for e in by_kind("opponent", p)}
        base_opp = series(opponent[0]["days"], "bot")
        progress = by_kind("progress", p)
        lines += ["", f"## {p}", "", f"Distinct versions: rounds {', '.join(map(str, distinct_rounds))}.", ""]
        lines += [
            "| Round | Version | Tournament score | Static | Static vs round 0 | Versus opponent's final "
            "| … vs round 0 | Progress |",
            "|---|---|---|---|---|---|---|---|",
        ]
        player_data = []
        for v in rounds:
            r, vr = v["round"], version_of[v["round"]]
            s = series(static[vr]["days"], "bot")
            st, gain = estimate(s), paired(s, base)
            opp_series = series(opponent[vr]["days"], "bot")
            opp, opp_gain = estimate(opp_series), paired(opp_series, base_opp)
            earlier = [e for e in progress if e["job"]["round"] == vr]
            diffs = [paired(series(e["days"], "new"), series(e["days"], "old")) for e in earlier]
            prog = statistics.fmean(d.mean for d in diffs) if diffs else None
            wins = sum(d.low > 0 for d in diffs)
            losses = sum(d.high < 0 for d in diffs)
            if r != vr:
                prog_text = f"same code as round {vr}"
            elif diffs:
                prog_text = f"{prog:+.2f} (beats {wins}, loses to {losses} of {len(diffs)} earlier)"
            else:
                prog_text = "–"
            score = None if r in forfeited else round_scores[r][p]
            score_text = f"{score:+.2f}" if score is not None else ("forfeit" if p in forfeited[r] else "automatic win")
            lines.append(
                f"| {r} | r{vr} | {score_text} | {_fmt(st)} | "
                f"{'–' if vr == 0 else _fmt(gain)} | {_fmt(opp)} | {'–' if vr == 0 else _fmt(opp_gain)} | {prog_text} |"
            )
            player_data.append(
                {"round": r, "version": vr, "tournament": score, "static": st, "static_gain": gain,
                 "versus_opponent": opp, "versus_opponent_gain": opp_gain, "progress": prog, "beats": wins,
                 "loses": losses, "earlier": len(diffs)}
            )  # fmt: skip
        scored = [d for d in player_data if d["round"] > 0 and d["tournament"] is not None]
        tournament_scores = [d["tournament"] for d in scored]
        statics = [d["static"].mean for d in scored]
        corr = statistics.correlation(tournament_scores, statics) if len(set(statics)) > 1 else float("nan")
        excluded = f", without forfeited round(s) {', '.join(map(str, sorted(forfeited)))}" if forfeited else ""
        lines += [
            "",
            f"Correlation between tournament score and static score over rounds 1–{max(round_scores)}{excluded}: "
            f"{corr:.2f}.",
        ]
        for e in by_kind("control", p):
            ctrl = paired(series(e["days"], "new"), series(e["days"], "old"))
            lines.append(
                f"Control (validation (d)): round {e['job']['round']} vs round {e['job']['versus']}, same code: "
                f"{_fmt(ctrl)} — {'pass' if not ctrl.significant else 'FAIL'}."
            )
            data.setdefault("controls", {})[p] = ctrl
        data["players"][p] = player_data
        lines += _agreement(p, progress, static)
        data.setdefault("pairs", {})[p] = [
            {"new": e["job"]["round"], "old": e["job"]["versus"],
             "diff": paired(series(e["days"], "new"), series(e["days"], "old"))}
            for e in progress
        ]  # fmt: skip
    (out / "progress.json").write_text(json.dumps(data, default=lambda o: o.__dict__, indent=1))
    text = "\n".join(lines) + "\n"
    (out / "progress.md").write_text(text)
    return text


def _verdict(est: Estimate) -> int:
    return 1 if est.low > 0 else -1 if est.high < 0 else 0


def _agreement(player: str, progress: list[dict], static: dict[int, dict]) -> list[str]:
    """RQ1: does beating an earlier version head-to-head mean being better on the absolute (static) metric?"""
    if not progress:
        return []
    rows = []
    for e in progress:
        new, old = e["job"]["round"], e["job"]["versus"]
        h2h = paired(series(e["days"], "new"), series(e["days"], "old"))
        absolute = paired(series(static[new]["days"], "bot"), series(static[old]["days"], "bot"))
        rows.append((new, old, h2h, absolute))
    same = sum(_verdict(h) == _verdict(a) for *_, h, a in rows)
    lines = [
        "",
        f"Head-to-head vs static, over {len(rows)} version pairs: the same significant verdict in {same}.",
    ]
    if len(rows) > 2:
        corr = statistics.correlation([h.mean for *_, h, _ in rows], [a.mean for *_, a in rows])
        lines[-1] += f" Correlation of the two differences: {corr:.2f}."
    split = [r for r in rows if _verdict(r[2]) == 1 and _verdict(r[3]) <= 0]
    if split:
        lines += ["", "Pairs where the newer version wins head-to-head but is not better on the static metric:", ""]
        lines += ["| Newer | Older | Head-to-head | Static difference |", "|---|---|---|---|"]
        lines += [f"| r{n} | r{o} | {_fmt(h)} | {_fmt(a)} |" for n, o, h, a in sorted(split)]
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tournament", nargs="?", type=Path, help="Tournament log directory")
    parser.add_argument("--out", type=Path, help="Working and output directory")
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--jobs", type=int, default=CONTAINER_JOBS, help=argparse.SUPPRESS)
    parser.add_argument("--runtime", type=Path, help=argparse.SUPPRESS)
    parser.add_argument(
        "--decision-timeout",
        type=float,
        default=0.5,
        help="Evaluation timeout; recorded separately from tournament timeout",
    )
    parser.add_argument("--plan-only", action="store_true", help="Rebuild versions and plan jobs, do not run")
    args = parser.parse_args(argv)
    if args.worker:
        worker(args.worker, args.jobs, args.runtime)
        return 0
    args.out.mkdir(parents=True, exist_ok=True)
    versions = rebuild_versions(args.tournament, args.out)
    (args.out / "versions.json").write_text(json.dumps(versions, indent=1))
    market = tournament_market(args.tournament, decision_timeout=args.decision_timeout)
    jobs = plan_jobs(versions, market)
    (args.out / "jobs.json").write_text(json.dumps(jobs, indent=1))
    days = sum(job["days"] for job in jobs)
    label = market[0] if market else "v1"
    print(f"{len(versions)} round versions, {len(jobs)} lineups, {days} simulated days, market {label}")
    if args.plan_only:
        return 0
    run_in_docker(args.out)
    print(report(args.out, versions, args.tournament))
    return 0


if __name__ == "__main__":
    sys.exit(main())
