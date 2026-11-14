"""Trusted evaluation adapter. Production always executes policies inside Docker."""

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from .artifacts import SnapshotStore, atomic_json, digest, exclusive, read_json, tree_files
from .protocol import Scenario

ARENA = Path(__file__).resolve().parents[2] / "arenas" / "marketclash"
RUNTIME = ARENA / "runtime"
ASSETS = Path(__file__).parent / "assets"


def engine_hash() -> str:
    return digest(tree_files(RUNTIME))


def image_id(tag: str) -> str:
    return subprocess.check_output(["docker", "image", "inspect", "--format", "{{.Id}}", tag], text=True).strip()


def build_images():
    # Send only engine/public assets to Docker, never logs, credentials, or the repository history.
    with tempfile.TemporaryDirectory(prefix="market-social-build-") as tmp:
        root = Path(tmp)
        for source, target in (
            (RUNTIME, root / "codeclash/arenas/marketclash/runtime"),
            (ASSETS, root / "codeclash/experiments/market_social/assets"),
        ):
            for name in tree_files(source):
                (target / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / name, target / name)
        for kind in ("editor", "runner"):
            subprocess.run(
                [
                    "docker",
                    "build",
                    "-f",
                    str(root / "codeclash/experiments/market_social/assets" / f"{kind}.Dockerfile"),
                    "-t",
                    f"codeclash/market-social-{kind}:v1",
                    str(root),
                ],
                check=True,
            )


def static_check(path: Path) -> str:
    try:
        files = tree_files(path)
        if "trader.py" not in files:
            return "missing_entrypoint"
        modules = {Path(p).parts[0].removesuffix(".py") for p in files}
        allowed = sys.stdlib_module_names | {"numpy"} | modules
        for name in files:
            if not name.endswith(".py"):
                continue
            tree = ast.parse((path / name).read_text(), filename=name)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and not node.level:
                    imports = [(node.module or "").split(".")[0]]
                else:
                    continue
                if any(module not in allowed for module in imports):
                    return "unsupported_dependency"
        return ""
    except (ValueError, OSError, UnicodeError, SyntaxError) as exc:
        return f"invalid_source:{type(exc).__name__}"


class TrustedRunner:
    def __init__(
        self,
        store: SnapshotStore,
        cache: Path,
        scenario: Scenario,
        *,
        image: str,
        expected_engine: str,
        local_test: bool = False,
    ):
        self.store, self.cache, self.scenario = store, cache, scenario
        self.image, self.expected_engine, self.local_test = image, expected_engine, local_test
        cache.mkdir(parents=True, exist_ok=True)
        self.hits = 0
        self.executions = 0

    @property
    def execution_backend(self):
        return "local-engineering" if self.local_test else "docker-volume-v1"

    def _check_engine(self):
        if engine_hash() != self.expected_engine:
            raise RuntimeError("Runtime changed after freeze")

    def _execute(self, batch: Path, args: list[str], *, validator=False):
        script = "validate_policy.py" if validator else "run_market.py"
        container_name = f"market-social-eval-{uuid.uuid4().hex}"
        if self.local_test:
            # Only the test suite / fixed starter smoke command constructs this backend.
            path = ASSETS / script if validator else RUNTIME / script
            command = [sys.executable, str(path), *args]
            command = [s.replace("/batch/", str(batch) + "/") for s in command]
            env = {**os.environ, "PYTHONPATH": str(RUNTIME), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
        else:
            command = [
                "docker",
                "create",
                "--name",
                container_name,
                "--network",
                "none",
                "--cpus",
                "1",
                "--memory",
                "2g",
                "--pids-limit",
                "128",
                "--security-opt",
                "no-new-privileges",
                "--cap-drop",
                "NET_RAW",
                "--read-only",
                "--tmpfs",
                "/tmp:rw,nosuid,size=64m",
                "--volume",
                "/batch",
                self.image,
                "python",
                f"/engine/{script}",
                *args,
            ]
            env = None
        timeout = 120 + self.scenario.steps * self.scenario.decision_timeout * 30
        started = time.monotonic()
        started_at = time.time()
        exit_code = None
        try:
            with (batch / "execution.log").open("w") as log:
                if self.local_test:
                    completed = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=timeout, env=env)
                    exit_code = completed.returncode
                else:
                    # Host shares on macOS/Colima can defeat Unix UID permission checks.
                    # All policy execution and private files therefore live in a native
                    # Docker volume. Copy back only trusted outputs after policies exit.
                    subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
                    subprocess.run(
                        ["docker", "cp", f"{batch.resolve()}/.", f"{container_name}:/batch"],
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        check=True,
                    )
                    subprocess.run(
                        ["docker", "start", "-a", container_name],
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        timeout=timeout,
                        check=False,
                    )
                    state = json.loads(
                        subprocess.check_output(
                            ["docker", "inspect", "--format", "{{json .State}}", container_name], text=True
                        )
                    )
                    if state["Status"] != "exited":
                        raise RuntimeError("Trusted container did not exit normally")
                    exit_code = state["ExitCode"]
                    subprocess.run(
                        ["docker", "cp", f"{container_name}:/batch/private/.", str((batch / "private").resolve())],
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        check=True,
                    )
        finally:
            if not self.local_test:
                subprocess.run(
                    ["docker", "rm", "-f", "-v", container_name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
            atomic_json(
                batch / "execution.json",
                {
                    "backend": self.execution_backend,
                    "started_at": started_at,
                    "finished_at": time.time(),
                    "wall_seconds": time.monotonic() - started,
                    "exit_code": exit_code,
                },
            )
        if exit_code:
            raise RuntimeError(f"Trusted runner failed ({exit_code}); inspect {batch / 'execution.log'}")

    def validate(self, snapshot: str) -> str:
        self._check_engine()
        source = self.store.path(snapshot)
        invalid = static_check(source)
        if invalid:
            return invalid
        key = digest(
            {
                "validation": snapshot,
                "engine": self.expected_engine,
                "image": self.image,
                "scenario": self.scenario.to_dict(),
                "execution_backend": self.execution_backend,
                "validator": hashlib.sha256((ASSETS / "validate_policy.py").read_bytes()).hexdigest(),
            }
        )
        saved = self.cache / f"validate-{key}.json"
        with exclusive(self.cache / "locks" / f"validate-{key}", wait=True):
            return self._validate_uncached(snapshot, saved)

    def _validate_uncached(self, snapshot, saved):
        if saved.exists():
            return read_json(saved)["invalid"]
        with tempfile.TemporaryDirectory(prefix="validate-", dir=self.cache) as tmp:
            batch = Path(tmp)
            batch.chmod(0o755)  # The worker can read its code; the output is in a private directory.
            self.store.materialize(snapshot, batch / "policy")
            (batch / "private").mkdir(mode=0o700)
            self._execute(
                batch,
                ["/batch/policy/trader.py", "/batch/private/result.json", str(self.scenario.decision_timeout)],
                validator=True,
            )
            result = read_json(batch / "private/result.json")
        atomic_json(saved, result)
        return result["invalid"]

    def evaluate(self, lineup: dict[str, str], days: list[int], *, slots: dict[str, str] | None = None) -> dict:
        self._check_engine()
        if not days or len(set(days)) != len(days) or any(type(s) is not int for s in days):
            raise ValueError("Evaluation requires unique integer day seeds")
        slots = slots or {name: f"slot{i}" for i, name in enumerate(sorted(lineup))}
        if set(slots) != set(lineup) or len(set(slots.values())) != len(lineup):
            raise ValueError("Slot mapping must be a bijection")
        if any(not slot.isidentifier() for slot in slots.values()):
            raise ValueError("Slots must be identifiers")
        for snapshot in lineup.values():
            self.store.path(snapshot)
        spec = {
            "lineup": lineup,
            "slots": slots,
            "day_seeds": days,
            "scenario": self.scenario.to_dict(),
            "engine": self.expected_engine,
            "image": self.image,
            "local_test": self.local_test,
            "execution_backend": self.execution_backend,
        }
        key = digest(spec)
        saved = self.cache / key / "result.json"
        with exclusive(saved.parent, wait=True):
            return self._evaluate_uncached(spec, key, saved)

    def _evaluate_uncached(self, spec, key, saved):
        lineup, days, slots = spec["lineup"], spec["day_seeds"], spec["slots"]
        if saved.exists():
            self.hits += 1
            return {**read_json(saved), "cache_hit": True, "executed_days": 0}
        directory = saved.parent
        directory.mkdir(parents=True, exist_ok=True)
        # Each retry starts from a fresh workspace; partial outputs never count as a result.
        batch = directory / "batch"
        if batch.exists():
            batch.rename(directory / f"interrupted-{uuid.uuid4().hex}")
        batch.mkdir(mode=0o755)
        (batch / "private").mkdir(mode=0o700)
        (batch / "private/days").mkdir(mode=0o700)
        for actor, snapshot in lineup.items():
            self.store.materialize(snapshot, batch / slots[actor])
        atomic_json(batch / "private/seeds.json", days)
        atomic_json(batch / "private/params.json", self.scenario.market_params)
        args = [
            "--day-seeds-file",
            "/batch/private/seeds.json",
            "--steps",
            str(self.scenario.steps),
            "--decision-timeout",
            str(self.scenario.decision_timeout),
            "--background",
            self.scenario.background,
            "--market-params",
            "@/batch/private/params.json",
            "--rng-mode",
            self.scenario.rng_mode,
            "--audit",
            "--isolate-bots",
            "--mark",
            "fundamental",
            "--memory-mb",
            str(self.scenario.memory_mb),
            "--max-policy-errors",
            str(self.scenario.max_policy_errors),
            "--output",
            "/batch/private/summary.json",
        ]
        for actor in sorted(lineup):
            args.extend(["--agent", f"{slots[actor]}=/batch/{slots[actor]}/trader.py"])
        self._execute(batch, args)
        rows = []
        for i, seed in enumerate(days):
            day = read_json(batch / f"private/days/day_{i}.json")
            if day["seed"] != seed or any(day["audit"][k] != 0 for k in ("cash_ticks", "position", "pnl_ticks")):
                raise RuntimeError("Seed/accounting invariant failed")
            rows.append(
                {
                    "seed": seed,
                    "bots": {
                        actor: {**day["bots"][slot], "pnl_ticks": day["audit"]["accounts"][slot]["pnl_ticks"]}
                        for actor, slot in slots.items()
                    },
                }
            )
        result = {**spec, "cache_key": key, "days": rows}
        atomic_json(saved, result)
        self.executions += 1
        return {**result, "cache_hit": False, "executed_days": len(days)}
