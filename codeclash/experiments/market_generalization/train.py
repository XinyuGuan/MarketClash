"""Resumable native-agent budget grid. Run with --help; no changes to PvP or the engine."""

import argparse
import gzip
import json
import logging
import math
import os
import secrets
import shutil
import subprocess
import tarfile
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path

import yaml

from codeclash import CONFIG_DIR, REPO_DIR
from codeclash.experiments.market_social.artifacts import atomic_json, exclusive
from codeclash.utils.yaml_utils import resolve_includes

from .protocol import day_schedule, jobs, paired_scores, project_day, public_day, read_json, sha256
from .infrastructure import freeze_workspace, response_error, validate_response
from .supervised_environment import InfrastructureFailure, SupervisedDockerEnvironment, assert_container_idle

HERE = Path(__file__).resolve().parent
RUNTIME = REPO_DIR / "codeclash/arenas/marketclash/runtime"
EDITOR_IMAGE = "codeclash/generalization-editor:20261128"
RUNNER_IMAGE = "codeclash/generalization-runner:20261128"
ACTORS = [f"p{i}" for i in range(4)]


def validate_competition(records, schedule, steps):
    expected = {(x['day'], x['seat_pass']): x for x in schedule}
    actual = {(x['day'], x['seat_pass']): x for x in records}
    if len(actual) != len(records) or actual.keys() != expected.keys():
        raise InfrastructureFailure('Competition is missing, duplicating, or adding simulation days')
    for key, record in actual.items():
        assignment = expected[key]
        if record['bindings'] != assignment['bindings'] or record['seed'] != assignment['seed']:
            raise InfrastructureFailure('Competition used unexpected identities or seeds')
        if set(record['bots']) != set(ACTORS) or set(record['scores']) != set(ACTORS):
            raise InfrastructureFailure('Competition did not report all four agents')
        if any(not math.isfinite(v) for v in record['scores'].values()):
            raise InfrastructureFailure('Competition produced a non-finite score')
        # Generated policy errors remain legitimate coding outcomes. Infrastructure
        # access is independently checked by the trusted runner before every batch.


def validate_initial_execution(records, steps):
    """The fixed starter must actually execute before any model is called.

    Zero PnL is legitimate. A disabled bot or zero decisions is not a valid
    evaluation of our known initial program; runtime startup errors can leave
    the numerical error counter at zero, so inspect execution explicitly.
    """
    failures = [
        {"day": record["day"], "seat_pass": record["seat_pass"], "actor": actor,
         "decisions": bot.get("decisions"), "disabled": bot.get("disabled"),
         "error_samples": bot.get("error_samples", [])}
        for record in records for actor, bot in record["bots"].items()
        if bot.get("disabled") or bot.get("decisions") != steps
    ]
    if failures:
        raise InfrastructureFailure("Initial program did not execute correctly; refusing LLM development: "
                           + json.dumps(failures[:4]))


def now():
    return datetime.now(UTC).isoformat()


def command(args, **kwargs):
    return subprocess.run(args, check=True, capture_output=True, **kwargs)


def gzip_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as stream:
        json.dump(data, stream, separators=(",", ":"))


def event(root, kind, **kwargs):
    line = {"utc": now(), "event": kind, **kwargs}
    with (root / "events.jsonl").open("a") as stream:
        stream.write(json.dumps(line) + "\n")
    print(json.dumps(line), flush=True)


def restore_interrupted_agent(agent, history, recorded_cost):
    """Restore conversation and native counters without granting a new allowance."""
    if history["info"]["exit_status"] != "OpenRouterAPIError":
        raise RuntimeError("Only an audited transport interruption can be resumed")
    if history["messages"][-1]["role"] != "exit":
        raise RuntimeError("Missing interrupted trajectory exit record")
    agent.n_calls = history["info"]["model_stats"]["api_calls"]
    agent.cost = recorded_cost
    add_messages = agent.add_messages
    first_messages = True

    def resume_messages(*messages):
        nonlocal first_messages
        if first_messages:
            first_messages = False
            if [m["role"] for m in messages] != ["system", "user"]:
                raise RuntimeError("Unexpected native agent initialization")
            return add_messages(*history["messages"][:-1])
        return add_messages(*messages)

    agent.add_messages = resume_messages


def build_images():
    with tempfile.TemporaryDirectory(prefix="mc-generalization-build-") as tmp:
        ctx = Path(tmp)
        shutil.copytree(RUNTIME, ctx / "runtime", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copy2(HERE / "evaluate_batch.py", ctx / "evaluate_batch.py")
        for kind, image in [("editor", EDITOR_IMAGE), ("runner", RUNNER_IMAGE)]:
            shutil.copy2(HERE / f"{kind}.Dockerfile", ctx / "Dockerfile")
            subprocess.run(["docker", "build", "-t", image, str(ctx)], check=True)


def frozen_config(design, markets):
    profile = yaml.safe_load(
        resolve_includes((CONFIG_DIR / "mini/market_generalization.yaml").read_text(), base_dir=CONFIG_DIR)
    )
    params = next(m["params"] for m in markets["markets"] if m["id"] == "S5")
    return {
        "version": 1,
        "infrastructure_version": 3,
        "execution_controls": {
            "supervised_commands": True, "terminal_timeout_seconds": 30,
            "observation_max_characters": 10000, "stop_queue_on_failure": True,
            "fresh_attempts_only": True,
        },
        "created_utc": now(),
        "agent": profile,
        "model": {
            **yaml.safe_load((CONFIG_DIR / 'mini/market_generalization_model.yaml').read_text()),
            "model_class": "openrouter",
            "model_name": "deepseek/deepseek-v4.1-flash",
            "model_kwargs": {
                "reasoning": {"effort": "low"},
                "provider": {"only": ["deepinfra/fp8"], "allow_fallbacks": False, "require_parameters": True},
            },
        },
        "market": params,
        "steps": 1000,
        "decision_timeout": 0.5,
        "development_seed_count": design["budget_grid"]["development_seed_count"],
        "transport_retries": 1,
        "jobs": jobs(design),
        "information": "public prices/trades, own execution statistics, anonymous scores; no engine or hidden state",
        "sampling": "provider defaults; no extra output/input-token cap or temperature override",
    }


def initialize(root, design, markets, *, excluded_seeds=()):
    root.mkdir(parents=True, exist_ok=True)
    if (root / "config.json").exists():
        raise FileExistsError("Experiment already initialized; use run/status to resume")
    config = frozen_config(design, markets)
    import minisweagent

    config["mini_version"] = minisweagent.__version__
    config["images"] = {
        kind: command(["docker", "image", "inspect", "--format", "{{.Id}}", tag], text=True).stdout.strip()
        for kind, tag in [("editor", EDITOR_IMAGE), ("runner", RUNNER_IMAGE)]
    }
    config["source_hashes"] = {
        str(p.relative_to(REPO_DIR)): sha256(p)
        for folder in [HERE, RUNTIME]
        for p in sorted(folder.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
    }
    for path in [REPO_DIR / 'codeclash/agents/minisweagent.py', REPO_DIR / 'codeclash/utils/environment.py',
                 CONFIG_DIR / 'mini/default.yaml', CONFIG_DIR / 'mini/market_generalization.yaml',
                 CONFIG_DIR / 'mini/market_generalization_model.yaml']:
        config['source_hashes'][str(path.relative_to(REPO_DIR))] = sha256(path)
    private = root / "private"
    private.mkdir(mode=0o700)
    secrets_by_run = {j["run_id"]: secrets.token_hex(32) for j in config["jobs"]}
    atomic_json(private / "seeds.json", secrets_by_run)
    (private / "seeds.json").chmod(0o600)
    used = set(excluded_seeds)
    registry = {}
    for job in config["jobs"]:
        rounds = {}
        for r in range(job["rounds"] + 1):
            schedule = day_schedule(
                secrets_by_run[job["run_id"]], r, config["development_seed_count"], 4, excluded_seeds=used
            )
            values = [a["seed"] for a in schedule[::2]]
            used.update(values)
            rounds[str(r)] = values
        registry[job["run_id"]] = rounds
    atomic_json(private / "day-seeds.json", registry)
    config["day_seed_registry_sha256"] = sha256(private / "day-seeds.json")
    atomic_json(root / "config.json", config)
    event(root, "initialized", jobs=len(config["jobs"]), mini_version=config["mini_version"])


def starter(root, config):
    """Only public assets are copied, never engine implementation or reference policies."""
    target = root / "starter"
    if target.exists():
        return target
    target.mkdir()
    shutil.copy2(RUNTIME / "multi/trader.py", target / "trader.py")
    readme = (RUNTIME / "multi/README.md").read_text().split("Day logs have schema")[0]
    readme = readme.replace(
        "the workspace provides rules and a simulator, without complete reference trading strategies.",
        "the workspace provides public rules; the trusted simulator runs outside it.",
    )
    (target / "README.md").write_text(
        readme + "\n\n## Development sandbox\n"
        "This workspace contains public documentation and your code. The trusted market engine is external.\n"
        "Use synthetic observations to test your policy; no hidden-value oracle or external network is provided.\n"
        "Store all code, dependencies and notes inside /workspace. Changes elsewhere are not submitted.\n"
        "Past feedback is at /logs/rounds/<round>/; read its README.md for the schema.\n"
    )
    from codeclash.arenas.marketclash.runtime.multi_asset_spec import MarketSpec

    params = config["market"]
    spec = MarketSpec(params)
    atomic_json(
        target / "market_params.json",
        {
            "symbols": list(params["symbols"]),
            "conversions": params["conversions"],
            "limits": spec.limits,
            "n_steps": config["steps"],
        },
    )
    atomic_json(target / "example_observation.json", spec.validation_observation(config["steps"]))
    (target / "docs").mkdir()
    shutil.copy2(target / "README.md", target / "docs/rules.md")
    return target


class Scheduler:
    def __init__(self, root, sim_workers=8, model_concurrency=4):
        self.root = root
        self.config = read_json(root / "config.json")
        if self.config.get('infrastructure_version') == 3:
            for relative, expected in self.config['source_hashes'].items():
                if sha256(REPO_DIR / relative) != expected:
                    raise InfrastructureFailure('Frozen source changed: ' + relative)
            if not self.config['model'].get('observation_template'):
                raise InfrastructureFailure('Frozen model lacks its observation template')
        self.secrets = read_json(root / "private/seeds.json")
        registry = root / "private/day-seeds.json"
        self.registered_days = read_json(registry) if registry.exists() else None
        self.simulations = ThreadPoolExecutor(sim_workers)
        self.model_slots = threading.BoundedSemaphore(model_concurrency)
        # Bound concurrent containers, not the number of independent runs. In
        # particular the 2 GB node must never start four editors plus a runner.
        self.container_slots = threading.BoundedSemaphore(int(os.environ.get('MARKETCLASH_CONTAINER_SLOTS', '24')))
        starter(root, self.config)

    def batch(self, round_dir, snapshots, assignments):
        with self.container_slots:
            self.check_storage()
            return self._batch(round_dir, snapshots, assignments)

    def check_storage(self):
        minimum = int(os.environ.get('MARKETCLASH_MIN_FREE_GIB', '6')) * 1024**3
        if shutil.disk_usage(self.root).free < minimum:
            raise InfrastructureFailure('Data disk reserve reached; refusing new work before writes fail')

    def _batch(self, round_dir, snapshots, assignments):
        """Independent Docker sandbox per identity binding, with seeds never on argv."""
        import uuid

        with tempfile.TemporaryDirectory(prefix="mc-generalization-task-") as tmp:
            task = Path(tmp)
            inputs, outputs = task / "input", task / "output"
            inputs.mkdir(mode=0o700)
            outputs.mkdir(mode=0o700)
            extra_mounts = []
            if os.environ.get("MARKETCLASH_DISK_WORKSPACES") == "1":
                # Put extracted bot workspaces on the same data volume as task
                # inputs/outputs, instead of Docker's root-disk writable layer.
                bots = task / "bots"
                # Each seat is made private to its own UID by run_market.
                # The shared parent must be traversable after that UID drop.
                bots.mkdir(mode=0o755)
                bots.chmod(0o755)
                extra_mounts = ["-v", f"{bots}:/bots"]
            for actor, archive in snapshots.items():
                shutil.copy2(archive, inputs / f"{actor}.tar.gz")
            atomic_json(
                inputs / "task.json",
                {
                    "bindings": assignments[0]["bindings"],
                    "steps": self.config["steps"],
                    "decision_timeout": self.config["decision_timeout"],
                },
            )
            atomic_json(inputs / "market.json", self.config["market"])
            atomic_json(inputs / "seeds.json", [a["seed"] for a in assignments])
            name = "mc-gen-sim-" + uuid.uuid4().hex[:12]
            cmd = [
                "docker",
                "run",
                "--rm",
                "--name",
                name,
                "--label",
                "marketclash.experiment=generalization",
                "--network",
                "none",
                "--cpus",
                "1",
                "--memory",
                "2g",
                "--pids-limit",
                "256",
                "--security-opt",
                "no-new-privileges",
                "-v",
                f"{inputs}:/input:ro",
                "-v",
                f"{outputs}:/output",
                *extra_mounts,
                self.config["images"]["runner"],
            ]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True)
                if proc.returncode:
                    raise RuntimeError(f"Evaluation failed: {proc.stderr[-3000:]} {proc.stdout[-1000:]}")
                records = []
                if self.config.get('infrastructure_version') == 3:
                    access = read_json(outputs / 'access-check.json')
                    if not access.get('passed') or set(access['seats']) != set(assignments[0]['bindings']):
                        raise InfrastructureFailure('Runner access validation is missing or incomplete')
                for i, assignment in enumerate(assignments):
                    raw = read_json(outputs / f"days/day_{i}.json")
                    if raw['n_steps'] != self.config['steps'] or set(raw['bots']) != set(assignment['bindings']):
                        raise InfrastructureFailure('Runner result has an unexpected horizon or participant set')
                    day, seat_pass = assignment["day"], assignment["seat_pass"]
                    prefix = f"day{day:03d}-seat{seat_pass}"
                    # The common public file is hard-linked into each private feedback folder later.
                    common = round_dir / "public" / f"{prefix}.json.gz"
                    gzip_json(common, public_day(raw))
                    for actor in ACTORS:
                        projected = project_day(raw, assignment["bindings"], actor, day, seat_pass)
                        gzip_json(round_dir / "feedback" / actor / f"{prefix}.json.gz", projected)
                    records.append(
                        {
                            "day": day,
                            "seat_pass": seat_pass,
                            "seed": assignment["seed"],
                            "bindings": assignment["bindings"],
                            "scores": projected["scores"],
                            "bots": {
                                actor: {
                                    k: v for k, v in raw["bots"][seat].items() if k not in ("equity_curve", "fill_log")
                                }
                                for seat, actor in assignment["bindings"].items()
                            },
                            "mark_price": raw["mark_price"],
                        }
                    )
                return records
            finally:
                subprocess.run(["docker", "rm", "-f", name], capture_output=True)

    def compete(self, run, job, r):
        out = run / "rounds" / f"{r:02d}"
        if (out / "completed.json").exists():
            return
        event(self.root, "competition_started", run_id=job["run_id"], round=r)
        started = time.time()
        snapshots = {a: out / "players" / a / "workspace.tar.gz" for a in ACTORS}
        schedule = day_schedule(self.secrets[job["run_id"]], r, self.config["development_seed_count"], 4)
        if self.registered_days is not None:
            seeds = self.registered_days[job["run_id"]][str(r)]
            for assignment in schedule:
                assignment["seed"] = seeds[assignment["day"]]
        # Group only identical bindings; no concurrent mutation of the same bot directory.
        groups = {}
        for assignment in schedule:
            key = tuple(assignment["bindings"].items())
            groups.setdefault(key, []).append(assignment)
        futures = [
            self.simulations.submit(self.batch, out, snapshots, group[i : i + 4])
            for group in groups.values()
            for i in range(0, len(group), 4)
        ]
        records = []
        for future in as_completed(futures):
            records.extend(future.result())
        records.sort(key=lambda d: (d["day"], d["seat_pass"]))
        validate_competition(records, schedule, self.config['steps'])
        if r == 0:
            validate_initial_execution(records, self.config["steps"])
        scores = paired_scores(records)
        gzip_json(out / "private_metrics.json.gz", records)
        for actor in ACTORS:
            feedback = out / "feedback" / actor
            atomic_json(
                feedback / "scores.json",
                {"round": r, "scores": scores, "daily_samples": len(schedule) // 2, "seat_assignments_per_seed": 2},
            )
            public = feedback / "public"
            public.mkdir(exist_ok=True)
            for p in (out / "public").glob("*.json.gz"):
                link = public / p.name
                if not link.exists():
                    os.link(p, link)
            (feedback / "README.md").write_text(
                "scores.json: anonymous mean PnL and paired daily scores. USD, not ticks.\n"
                "day*-seat*.json.gz: your execution statistics, fills, conversions and rejects.\n"
                "public/day*-seat*.json.gz: public quotes and trades (shared by all players).\n"
                "The two seat assignments for each day share external randomness; they are one paired sample.\n"
                "Use Python gzip/json to read individual files. No hidden values or future seeds are supplied.\n"
            )
        atomic_json(
            out / "completed.json",
            {
                "round": r,
                "scores": scores,
                "completed_utc": now(),
                "elapsed_seconds": time.time() - started,
                "simulation_days": len(schedule),
            },
        )
        event(
            self.root,
            "competition_completed",
            run_id=job["run_id"],
            round=r,
            seconds=time.time() - started,
            mean_pnl={a: s["mean_pnl"] for a, s in scores.items()},
        )

    def edit(self, run, job, actor, r):
        with self.container_slots:
            self.check_storage()
            return self._edit(run, job, actor, r)

    def _edit(self, run, job, actor, r):
        from minisweagent.models import get_model

        from codeclash.agents.minisweagent import ClashAgent
        from codeclash.utils.environment import ClashDockerEnvironment

        # Importing the historical wrapper sets 90; this experiment freezes ONE transport retry.
        os.environ["MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT"] = "2"
        output = run / "rounds" / f"{r:02d}" / "players" / actor
        output.mkdir(parents=True, exist_ok=True)
        if (output / "completed.json").exists():
            return read_json(output / "completed.json")
        resume = None
        if (output / "started.json").exists():
            if self.config.get('execution_controls', {}).get('fresh_attempts_only'):
                raise InfrastructureFailure('An interrupted phase cannot be resumed in the frozen new batch')
            manifest = output / "resume.json"
            if not manifest.exists():
                raise RuntimeError(f"Incomplete edit at {output}; refusing to repeat paid calls automatically")
            if (output / "resumed.json").exists():
                raise RuntimeError(f"Resume already attempted at {output}; a new audit is required")
            resume = read_json(manifest)
            for name in ("workspace", "trajectory", "requests"):
                if sha256(output / resume[name + "_file"]) != resume[name + "_sha256"]:
                    raise RuntimeError(f"Resume {name} checksum mismatch at {output}")
        feedback = run / "visible" / actor
        feedback.mkdir(parents=True, exist_ok=True)
        for previous in range(r):
            dst = feedback / "rounds" / str(previous)
            if not dst.exists():
                shutil.copytree(run / "rounds" / f"{previous:02d}" / "feedback" / actor, dst, copy_function=os.link)
        # Linux mountinfo exposes bind source paths. Do not leak condition/model IDs there.
        visible_tmp = tempfile.TemporaryDirectory(prefix="mc-visible-")
        visible_path = Path(visible_tmp.name) / "logs"
        shutil.copytree(feedback, visible_path, copy_function=os.link)
        workspace_mounts = []
        if os.environ.get("MARKETCLASH_DISK_WORKSPACES") == "1":
            editor_workspace = Path(visible_tmp.name) / "workspace"
            editor_workspace.mkdir(mode=0o700)
            workspace_mounts = ["-v", f"{editor_workspace}:/workspace"]
        supervised = self.config.get('execution_controls', {}).get('supervised_commands', False)
        environment_type = SupervisedDockerEnvironment if supervised else ClashDockerEnvironment
        supervision_mounts = (['-v', f'{HERE / "command_supervisor.py"}:/opt/marketclash/command_supervisor.py:ro']
                              if supervised else [])
        if supervised and not workspace_mounts:
            raise InfrastructureFailure('Supervised editors require an explicit persistent workspace mount')
        env = environment_type(
            **({'command_receipts': output / 'commands'} if supervised else {}),
            image=self.config["images"]["editor"],
            cwd="/workspace",
            container_timeout="infinity",
            env={"PAGER": "cat", "PIP_PROGRESS_BAR": "off"},
            forward_env=[],
            run_args=[
                "--rm",
                "--network",
                "none",
                "--cpus",
                "1",
                "--memory",
                "2g",
                "--pids-limit",
                "256",
                "--security-opt",
                "no-new-privileges",
                "--label",
                "marketclash.experiment=generalization",
                "-v",
                f"{visible_path}:/logs:ro",
                *workspace_mounts,
                *supervision_mounts,
                *(['--read-only', '--tmpfs', '/tmp:rw,nosuid,size=256m',
                   '--tmpfs', '/root:rw,nosuid,size=64m'] if supervised else []),
            ],
        )
        started = time.time()
        try:
            previous = run / "rounds" / f"{r - 1:02d}" / "players" / actor / "workspace.tar.gz"
            workspace = output / resume["workspace_file"] if resume else previous
            with workspace.open("rb") as stream:
                command(
                    ["docker", "exec", "-i", env.container_id, "tar", "-xzf", "-", "-C", "/workspace"], stdin=stream
                )
            model = get_model(config=self.config["model"])
            original_query = model._query
            calls = (
                [json.loads(line) for line in (output / resume["requests_file"]).read_text().splitlines()
                 if "usage" in json.loads(line)]
                if resume else []
            )

            def tracked_query(*args, **kwargs):
                with self.model_slots:
                    t = time.time()
                    try:
                        response = original_query(*args, **kwargs)
                    except Exception as e:
                        row = {"utc": now(), "seconds": time.time() - t, "error_type": type(e).__name__}
                        with (output / "requests.jsonl").open("a") as stream:
                            stream.write(json.dumps(row) + "\n")
                        raise
                    row = {
                        "utc": now(),
                        "seconds": time.time() - t,
                        "id": response.get("id"),
                        "model": response.get("model"),
                        "provider": response.get("provider"),
                        "usage": response.get("usage", {}),
                    }
                    calls.append(row)
                    if error := response_error(response):
                        row["response_error"] = ({"code": error.get("code"), "message": str(error.get("message"))[:2000]}
                                                 if isinstance(error, dict) else {"message": str(error)[:2000]})
                    with (output / "requests.jsonl").open("a") as stream:
                        stream.write(json.dumps(row) + "\n")
                    return validate_response(response)

            model._query = tracked_query
            logger = logging.getLogger(f"{job['run_id']}.{actor}.r{r}")
            agent = ClashAgent(
                model,
                env,
                logger=logger,
                **{**self.config["agent"], "step_limit": job["step_limit"], "output_path": output / "trajectory.json"},
            )
            # Format errors also incur API cost. Include them in the native $1 check.
            query = agent.query

            def counted_query():
                try:
                    return query()
                finally:
                    agent.cost = sum(c["usage"].get("cost", 0) for c in calls)

            agent.query = counted_query
            if resume:
                history = read_json(output / resume["trajectory_file"])
                restore_interrupted_agent(agent, history, sum(c["usage"].get("cost", 0) for c in calls))
            atomic_json(
                output / ("resumed.json" if resume else "started.json"),
                {
                    "utc": now(),
                    "container_id": env.container_id,
                    "previous_workspace_sha256": sha256(previous),
                    "step_limit": job["step_limit"],
                },
            )
            event(self.root, "edit_started", run_id=job["run_id"], actor=actor, round=r)
            result = agent.run(
                task="",
                game_description=(
                    f"You are {actor}, one of 4 anonymous competing coding agents. Develop trader.py to maximize "
                    f"your own mean daily PnL and outperform the other programs in the shared market. "
                    f"This is development round {r} of {job['rounds']}, with at most {job['step_limit']} model turns "
                    "and the $1 per-round cost limit. Read README.md for the multi-asset API and scoring. "
                    "The source market has five assets (A, B, C1, C2, C3), 105 background traders, "
                    "1000 steps per day. A and B are convertible 1:1; the other assets are independent. "
                    "Programs observe public order books/trades and their own account, never hidden values. "
                    f"Each development competition uses {self.config['development_seed_count']} new random days "
                    "and two seat assignments per day. "
                    "Your /logs/rounds directory contains the allowed previous scores and public/own logs. "
                    "No opponent source, engine source, network or hidden-test results are available. "
                    "Use your terminal to inspect allowed files, edit, write tests and leave notes for later rounds. "
                    "All four players finish editing before the next competition. The final code is retained even "
                    "if its score decreases. Store dependencies in /workspace; files elsewhere are not submitted."
                    + (" Each terminal action includes all child/background processes and has a 30-second timeout. "
                       "Background processes must finish within that action; on timeout remaining children are "
                       "terminated and the result says so. Inspect partial files after a timeout. "
                       "Long terminal output is shown as its first and last 5000 characters."
                       if supervised else '')
                ),
                working_dir="/workspace",
                player_id=actor,
                round=r,
                rounds=job["rounds"],
            )
            if supervised and result.get('exit_status') not in {'Submitted', 'LimitsExceeded', 'RepeatedFormatError'}:
                raise InfrastructureFailure('Unexpected agent termination: ' + str(result.get('exit_status')))
            barrier = assert_container_idle(env.container_id) if supervised else None
            command(
                [
                    "docker",
                    "exec",
                    env.container_id,
                    "bash",
                    "-lc",
                    "git -c core.hooksPath=/dev/null -c core.fsmonitor=false add -A && "
                    "(git -c core.fsmonitor=false diff --cached --quiet || "
                    "git -c core.hooksPath=/dev/null -c gc.auto=0 -c maintenance.auto=false commit -qm 'Round update')",
                ]
            )
            archive = output / "workspace.tar.gz"
            if supervised:
                assert_container_idle(env.container_id)
            freeze_workspace(env.container_id, archive)
            # Consume the complete gzip stream before publishing the completion
            # marker. This also verifies the final checksum/trailer, not just tar headers.
            with gzip.open(archive, 'rb') as saved:
                for _ in iter(lambda: saved.read(1024 * 1024), b''):
                    pass
            usage = {
                "input_tokens": sum(c["usage"].get("prompt_tokens", 0) for c in calls),
                "output_tokens": sum(c["usage"].get("completion_tokens", 0) for c in calls),
                "reasoning_tokens": sum(
                    c["usage"].get("completion_tokens_details", {}).get("reasoning_tokens", 0) for c in calls
                ),
                "cached_tokens": sum(
                    c["usage"].get("prompt_tokens_details", {}).get("cached_tokens", 0) for c in calls
                ),
                "cost_usd": sum(c["usage"].get("cost", 0) for c in calls),
            }
            done = {
                "actor": actor,
                "round": r,
                "completed_utc": now(),
                "exit_status": result["exit_status"],
                "elapsed_seconds": time.time() - started,
                "model_turns": agent.n_calls,
                "http_attempts": len((output / "requests.jsonl").read_text().splitlines()),
                "workspace_sha256": sha256(archive),
                "publication_barrier": barrier,
                **usage,
            }
            atomic_json(output / "completed.json", done)
            with (
                (output / "trajectory.json").open("rb") as source,
                gzip.open(output / "trajectory.json.gz", "wb") as dest,
            ):
                shutil.copyfileobj(source, dest)
            (output / "trajectory.json").unlink()
            event(self.root, "edit_completed", run_id=job["run_id"], **done)
            return done
        except Exception:
            # Preserve failure evidence; this batch restarts failed runs from scratch.
            if env.container_id:
                checkpoint = output / "interrupted.workspace.tar.gz"
                saved = False
                try:
                    freeze_workspace(env.container_id, checkpoint)
                    saved = True
                except Exception as checkpoint_error:
                    event(self.root, "checkpoint_error", run_id=job["run_id"], actor=actor,
                          round=r, error=str(checkpoint_error))
                event(self.root, "edit_interrupted_checkpoint", run_id=job["run_id"], actor=actor,
                      round=r, saved=saved)
            raise
        finally:
            subprocess.run(["docker", "rm", "-f", env.container_id], capture_output=True)
            env.container_id = None
            visible_tmp.cleanup()

    def run_job(self, job):
        run = self.root / "runs" / job["run_id"]
        run.mkdir(parents=True, exist_ok=True)
        if (run / "completed.json").exists():
            return
        with exclusive(run):
            started = time.time()
            atomic_json(run / "job.json", job)
            atomic_json(run / "status.json", {"state": "running", "started_utc": now()})
            try:
                r0 = run / "rounds/00/players"
                if not r0.exists():
                    # Same initial archive for all actors and conditions, including local git history.
                    initial = self.root / "initial.tar.gz"
                    for actor in ACTORS:
                        dst = r0 / actor / "workspace.tar.gz"
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(initial, dst)
                self.compete(run, job, 0)
                for r in range(1, job["rounds"] + 1):
                    atomic_json(run / "status.json", {"state": "editing", "round": r, "updated_utc": now()})
                    with ThreadPoolExecutor(4) as pool:
                        futures = [pool.submit(self.edit, run, job, a, r) for a in ACTORS]
                        for future in futures:
                            future.result()
                    atomic_json(run / "status.json", {"state": "competing", "round": r, "updated_utc": now()})
                    self.compete(run, job, r)
                done = {
                    "completed_utc": now(),
                    "elapsed_seconds_this_invocation": time.time() - started,
                    "rounds": job["rounds"],
                }
                atomic_json(run / "completed.json", done)
                atomic_json(run / "status.json", {"state": "completed", **done})
                event(self.root, "run_completed", run_id=job["run_id"], **done)
            except Exception as e:
                atomic_json(run / "status.json", {"state": "error", "error": str(e), "utc": now()})
                event(self.root, "run_error", run_id=job["run_id"], error=str(e))
                raise

    def ensure_initial(self):
        if (self.root / "initial.tar.gz").exists():
            return
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "workspace"
            shutil.copytree(self.root / "starter", source)
            # Use the frozen editor's Git on every host; the coordinator image
            # intentionally has no Git installation of its own.
            command(['docker', 'run', '--rm', '--network', 'none', '-v', f'{source}:/workspace',
                     self.config['images']['editor'], 'bash', '-lc',
                     "git init -q && git config user.name Player && "
                     "git config user.email player@codeclash.com && git add . && "
                     "git commit -qm 'Initial public workspace'"])
            with tarfile.open(self.root / "initial.tar.gz", "w:gz") as archive:
                archive.add(source, arcname=".")

    def run(self, workers=1, limit=None):
        self.ensure_initial()
        pending = [j for j in self.config["jobs"] if self.is_pending(j)]
        if limit:
            pending = pending[:limit]
        with exclusive(self.root / "queue"), ThreadPoolExecutor(workers) as pool:
            event(self.root, "queue_started", jobs=len(pending), workers=workers)
            # Keep failures isolated; only an explicit reset admits a failed run again.
            failed = []
            active = {}
            it = iter(pending)
            for j in list(pending)[:workers]:
                next(it)
                active[pool.submit(self.run_job, j)] = j
            while active:
                future = next(as_completed(active))
                finished = active.pop(future)
                try:
                    future.result()
                except Exception as error:
                    failed.append(finished["run_id"])
                    event(self.root, "queue_run_failed", run_id=finished["run_id"], error=str(error))
                    if self.config.get('execution_controls', {}).get('stop_queue_on_failure'):
                        # In-flight independent trajectories may finish; no fresh
                        # trajectories are admitted after an unhandled failure.
                        it = iter(())
                        atomic_json(self.root / 'queue-halted.json', {
                            'utc': now(), 'run_id': finished['run_id'], 'error': str(error),
                        })
                job = next(it, None)
                if job:
                    active[pool.submit(self.run_job, job)] = job
            event(self.root, "queue_completed", failed_runs=failed)

    def is_pending(self, job):
        run = self.root / "runs" / job["run_id"]
        if (run / "completed.json").exists():
            return False
        state = read_json(run / "status.json") if (run / "status.json").exists() else {"state": "pending"}
        return state["state"] == "pending"


def status(root):
    config = read_json(root / "config.json")
    runs = []
    for job in config["jobs"]:
        run = root / "runs" / job["run_id"]
        state = read_json(run / "status.json") if (run / "status.json").exists() else {"state": "pending"}
        edits = [read_json(p) for p in run.glob("rounds/*/players/*/completed.json")]
        state.update(
            run_id=job["run_id"],
            edits_completed=len(edits),
            cost_usd=sum(e["cost_usd"] for e in edits),
            tokens=sum(e["input_tokens"] + e["output_tokens"] for e in edits),
        )
        runs.append(state)
    counts = {s: sum(r["state"] == s for r in runs) for s in sorted({r["state"] for r in runs})}
    return {
        "utc": now(),
        "counts": counts,
        "edits_completed": sum(r["edits_completed"] for r in runs),
        "cost_usd": sum(r["cost_usd"] for r in runs),
        "tokens": sum(r["tokens"] for r in runs),
        "active": [r for r in runs if r["state"] not in ("pending", "completed")],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "init", "run", "status"])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument(
        "--design", type=Path, default=REPO_DIR / "docs/plans/code-adaptation-generalization-design.json"
    )
    parser.add_argument(
        "--markets", type=Path, default=REPO_DIR / "docs/plans/code-adaptation-generalization-markets.json"
    )
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--sim-workers", type=int, default=8)
    parser.add_argument("--model-concurrency", type=int, default=4)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.action == "build":
        build_images()
    elif args.action == "init":
        initialize(args.root, read_json(args.design), read_json(args.markets))
    elif args.action == "run":
        if not os.environ.get("OPENROUTER_API_KEY"):
            raise RuntimeError("OPENROUTER_API_KEY is missing")
        Scheduler(args.root.resolve(), args.sim_workers, args.model_concurrency).run(args.workers, args.limit)
    else:
        print(json.dumps(status(args.root), indent=2))


if __name__ == "__main__":
    main()
