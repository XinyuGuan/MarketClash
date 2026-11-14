"""Freeze inputs and orchestrate independent, paired development runs."""

import hashlib
import importlib.metadata
import platform
import shutil
import subprocess
import tempfile
from dataclasses import asdict
from pathlib import Path

from .artifacts import SnapshotStore, atomic_json, digest, exclusive, read_json, tree_files
from .budget import BudgetLimits
from .controller import Controller
from .editor import CodingEditor, NoopEditor
from .protocol import PROTOCOL_VERSION, Scenario, condition_order, seed_registry
from .runner import ARENA, RUNTIME, TrustedRunner, engine_hash, image_id
from .scheduling import ordered_map


def source_hash():
    return digest(tree_files(Path(__file__).parent))


def versions():
    return {
        "python": platform.python_version(),
        **{name: importlib.metadata.version(name) for name in ("mini-swe-agent", "requests", "pyyaml")},
    }


def verify_runner_image(image):
    files = tree_files(RUNTIME)
    script = (
        "import hashlib,json;from pathlib import Path; "
        f"files={list(files)!r}; "
        "print(json.dumps({p:hashlib.sha256((Path('/engine')/p).read_bytes()).hexdigest() for p in files}))"
    )
    output = subprocess.check_output(
        ["docker", "run", "--rm", "--network", "none", image, "python", "-c", script], text=True
    )
    import json

    if json.loads(output) != files:
        raise RuntimeError("Runner image differs from runtime; rebuild the experiment images")


def freeze(root: Path, config: dict, *, engineering=False, local_test=False, pilot=False):
    with exclusive(root):
        root.chmod(0o700)
        if (root / "manifest.json").exists():
            raise FileExistsError("Experiment already frozen; use a new output directory")
        config = dict(config)
        allowed = {
            "blocks",
            "rounds",
            "development_days",
            "test_days",
            "master_seed",
            "model",
            "budget",
            "scenario",
            "images",
            "workers",
        }
        if set(config) - allowed:
            raise ValueError(f"Unknown experiment fields: {set(config) - allowed}")
        for key, default in (
            ("blocks", 6),
            ("rounds", 5),
            ("development_days", 4),
            ("test_days", 32),
            ("master_seed", 20261113),
            ("workers", 1),
        ):
            config.setdefault(key, default)
            if type(config[key]) is not int or (key != "master_seed" and config[key] <= 0):
                raise ValueError(f"Invalid {key}")
        model = config.get("model", {})
        if not engineering and (not model.get("name") or model.get("provider") != "openrouter"):
            raise ValueError("Set an explicit model.name and model.provider=openrouter before freezing")
        if any("key" in key.lower() and key != "api_key_env" for key in model):
            raise ValueError("Store credentials in an environment variable, not configuration")
        if local_test and not engineering:
            raise ValueError("Local execution is only available for fixed-program engineering tests")
        limits = BudgetLimits(**config.get("budget", {}))
        scenario_config = dict(config.get("scenario", {}))
        scenario_config.setdefault("market_params", read_json(RUNTIME / "market_params.json"))
        scenario = Scenario(**scenario_config)
        config["budget"] = asdict(limits)
        config["scenario"] = scenario.to_dict()
        config["model"] = model
        config["images"] = config.get(
            "images", {"editor": "codeclash/market-social-editor:v1", "runner": "codeclash/market-social-runner:v1"}
        )
        if set(config["images"]) != {"editor", "runner"}:
            raise ValueError("Configure exactly an editor and a runner image")
        images = {kind: "local-engineering" if local_test else image_id(tag) for kind, tag in config["images"].items()}
        if not local_test:
            verify_runner_image(images["runner"])
        store = SnapshotStore(root / "snapshots")
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            source = Path(tmp)
            shutil.copyfile(RUNTIME / "trader.py", source / "trader.py")
            starter = store.capture(source)
            references = {}
            for member in read_json(ARENA / "panel/panel.json")["members"]:
                if member["name"] not in ("inventory_mm", "momentum", "mean_reversion"):
                    continue
                path = ARENA / "panel" / member["file"]
                if hashlib.sha256(path.read_bytes()).hexdigest() != member["sha256"]:
                    raise ValueError("Reference panel hash mismatch")
                shutil.copyfile(path, source / "trader.py")
                references[member["name"]] = {"snapshot": store.capture(source), "source_sha256": member["sha256"]}
        if len(references) != 3:
            raise ValueError("Missing reference programs")
        seeds = seed_registry(
            config["master_seed"], config["blocks"], config["rounds"], config["development_days"], config["test_days"]
        )
        phase = "engineering" if engineering else "pilot" if pilot else "formal"
        development_days, evaluation_days = seeds["development"], seeds["test"]
        if phase != "formal":
            count = config["blocks"] * config["rounds"] * config["development_days"]
            development_days = {
                str(b): {
                    str(r): seeds[phase][
                        ((b * config["rounds"] + r - 1) * config["development_days"]) : (
                            (b * config["rounds"] + r) * config["development_days"]
                        )
                    ]
                    for r in range(1, config["rounds"] + 1)
                }
                for b in range(config["blocks"])
            }
            evaluation_days = seeds[phase][count : count + config["test_days"]]
        manifest = {
            "protocol": PROTOCOL_VERSION,
            "config": config,
            "engineering": engineering,
            "phase": phase,
            "local_test": local_test,
            "engine_hash": engine_hash(),
            "source_hash": source_hash(),
            "versions": versions(),
            "images": images,
            "starter": starter,
            "references": references,
            "seeds": seeds,
            "development_schedule": development_days,
            "evaluation_seeds": evaluation_days,
            "condition_order": {str(b): condition_order(config["master_seed"], b) for b in range(config["blocks"])},
        }
        manifest["experiment_id"] = digest(manifest)
        atomic_json(root / "manifest.json", manifest)
        return manifest


def load(root: Path):
    manifest = read_json(root / "manifest.json")
    body = {k: v for k, v in manifest.items() if k != "experiment_id"}
    if digest(body) != manifest["experiment_id"]:
        raise ValueError("Frozen manifest changed")
    if manifest["engine_hash"] != engine_hash() or manifest["source_hash"] != source_hash():
        raise ValueError("Source changed after freeze; create a new experiment")
    if manifest["versions"] != versions():
        raise ValueError("Host dependencies changed after freeze")
    store = SnapshotStore(root / "snapshots")
    for snapshot in [manifest["starter"], *(r["snapshot"] for r in manifest["references"].values())]:
        store.path(snapshot)
    return manifest, store


def make_runner(root: Path, manifest, store):
    return TrustedRunner(
        store,
        root / "evaluations",
        Scenario(**manifest["config"]["scenario"]),
        image=manifest["images"]["runner"],
        expected_engine=manifest["engine_hash"],
        local_test=manifest["local_test"],
    )


def develop(root: Path):
    with exclusive(root):
        manifest, store = load(root)
        config = manifest["config"]

        def develop_block(block):
            # Each paired block owns its runner, ledgers, journals and editors.
            # Conditions and all within-run agent updates retain their frozen order.
            runner = make_runner(root, manifest, store)
            results = []
            for condition in manifest["condition_order"][str(block)]:
                run_root = root / "runs" / f"block-{block}" / condition
                editor = (
                    NoopEditor(store)
                    if manifest["engineering"]
                    else CodingEditor(store, run_root, config["model"], manifest["images"]["editor"])
                )
                result = Controller(
                    run_root,
                    store,
                    runner,
                    editor,
                    starter=manifest["starter"],
                    condition=condition,
                    block=block,
                    days=manifest["development_schedule"][str(block)],
                    limits=BudgetLimits(**config["budget"]),
                    experiment_id=manifest["experiment_id"],
                ).run()
                results.append({"block": block, "condition": condition, "final": result["final"]})
            return results

        blocks = ordered_map(develop_block, range(config["blocks"]), config["workers"])
        results = [run for block in blocks for run in block]
        final = {"experiment_id": manifest["experiment_id"], "runs": results}
        # Once development is complete, evaluation always uses these final accepted submissions.
        final["hash"] = digest(final)
        atomic_json(root / "final_submissions.json", final)
        return final
