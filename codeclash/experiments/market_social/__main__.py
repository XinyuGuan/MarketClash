"""Independent CLI: python -m codeclash.experiments.market_social --help."""

import argparse
import json
from pathlib import Path

from .evaluation import evaluate
from .experiment import develop, freeze
from .runner import build_images


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build-images", help="Build separate editor and runner images; leave the arena image unchanged")
    command = commands.add_parser("freeze", help="Freeze a configured experiment before any development")
    command.add_argument("--config", type=Path, required=True)
    command.add_argument("--out", type=Path, required=True)
    command.add_argument("--pilot", action="store_true", help="Use pilot seeds and label results as a pilot batch")
    for name in ("develop", "evaluate"):
        command = commands.add_parser(name)
        command.add_argument("--out", type=Path, required=True)
    command = commands.add_parser("smoke", help="Fixed-program, zero-LLM engineering test through the whole pipeline")
    command.add_argument("--out", type=Path, required=True)
    command.add_argument(
        "--local", action="store_true", help="Run only these known fixed programs locally, without Docker"
    )
    args = parser.parse_args(argv)
    if args.command == "build-images":
        build_images()
        return
    root = args.out.resolve()
    if args.command == "freeze":
        import yaml

        result = freeze(root, yaml.safe_load(args.config.read_text()), pilot=args.pilot)
        print(json.dumps({"experiment_id": result["experiment_id"], "out": str(root)}))
    elif args.command == "develop":
        result = develop(root)
        print(json.dumps({"completed_runs": len(result["runs"]), "final_hash": result["hash"]}))
    elif args.command == "evaluate":
        result = evaluate(root)
        print(json.dumps({key: result[key] for key in ("engineering", "n_blocks", "G", "I")}, indent=2))
    else:
        config = {
            "blocks": 1,
            "rounds": 1,
            "development_days": 1,
            "test_days": 1,
            "scenario": {"steps": 40},
            "master_seed": 0,
        }
        if not (root / "manifest.json").exists():
            freeze(root, config, engineering=True, local_test=args.local)
        from .experiment import load

        manifest, _ = load(root)
        if not manifest["engineering"] or manifest["local_test"] != args.local:
            raise ValueError("smoke requires its own engineering output directory")
        develop(root)
        result = evaluate(root)
        print(
            json.dumps(
                {"engineering": True, "n_blocks": result["n_blocks"], "G": result["G"], "I": result["I"]}, indent=2
            )
        )


if __name__ == "__main__":
    main()
