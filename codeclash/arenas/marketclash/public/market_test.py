#!/usr/bin/env python3
"""Submit a local workspace to MarketClash's host-side testing service."""

import argparse
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path


def submit_request(program, sims, workspace=Path("/workspace"), exchange=Path("/market-service")):
    """Publish only after copying the program and its dependencies out of the live workspace."""
    job = exchange / f"test-{time.time_ns()}-{os.getpid()}"
    job.mkdir()
    try:
        snapshot = job / "workspace"
        shutil.copytree(workspace, snapshot, symlinks=True,
                        ignore=shutil.ignore_patterns(".git", "__pycache__"))
        request = {"program": program, "sims": sims,
                   "program_sha256": hashlib.sha256((snapshot / program).read_bytes()).hexdigest()}
        pending = job / "request.tmp"
        pending.write_text(json.dumps(request))
        pending.rename(job / "request.json")
    except Exception:
        shutil.rmtree(job)
        raise
    return job


def prepare_output(path=None):
    """Reserve a fresh directory before submitting a test; never reuse old results."""
    output = Path(path or f"market-test-results-{time.time_ns()}-{os.getpid()}").resolve()
    output.mkdir(parents=True, exist_ok=False)
    return output


def publish_result(output, files):
    """Expose the complete response at once, replacing only the empty reservation."""
    staging = Path(tempfile.mkdtemp(prefix=f".{output.name}-", dir=output.parent))
    try:
        for name, content in files.items():
            path = staging / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        os.replace(staging, output)
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", nargs="?", default="trader.py", help="program relative to /workspace")
    parser.add_argument("--sims", type=int, default=2, help="number of development trading days")
    parser.add_argument("--output", help="new directory for public feedback (default: unique market-test-results-* directory)")
    args = parser.parse_args()
    program = Path(args.program).resolve()
    if not program.is_file() or not program.is_relative_to(Path("/workspace")):
        parser.error("program must be a file within /workspace")
    if args.sims < 1:
        parser.error("--sims must be positive")
    try:
        output = prepare_output(args.output)
    except FileExistsError:
        parser.error("--output already exists; choose a new directory or omit --output")
    print(f"Feedback will be saved to {output} when the test finishes.", flush=True)
    print("Saving workspace for development market test...", flush=True)
    job = submit_request(str(program.relative_to("/workspace")), args.sims)
    print(f"Submitted {job.name}; testing the saved copy.", flush=True)
    while not (job / "response.json").exists():
        time.sleep(0.1)
    response = json.loads((job / "response.json").read_text())
    if "error" in response:
        raise SystemExit(response["error"])
    publish_result(output, response["files"])
    shutil.rmtree(job)  # The host keeps the complete test record; this exchange is temporary.
    result = json.loads((output / "market_results.json").read_text())
    print(json.dumps(result, indent=2))
    print(f"Feedback saved to {output}")


if __name__ == "__main__":
    main()
