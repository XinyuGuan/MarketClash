"""Trusted Docker entrypoint. Only this process receives seeds and full game logs."""

import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path


def verify_access(run_market, seats):
    """Probe actual lowered UIDs before policy code can run or scores can exist."""
    agents = {seat: f'/bots/{seat}/trader.py' for seat in seats}
    uids = run_market.bot_uids(agents)
    probes = {}
    for seat in seats:
        # Exclusive random probe files never replace submitted files or follow
        # a submitted symlink. Remove them before actual policy execution.
        with tempfile.NamedTemporaryFile(mode='w', dir=Path('/bots') / seat,
                                         prefix='.trusted-access-', delete=False) as stream:
            stream.write('trusted-access-probe')
            probes[seat] = Path(stream.name)
    try:
        with run_market.private_bot_dirs(agents, uids):
            for seat in seats:
                code = (
                    'from pathlib import Path\n'
                    f'assert Path({str(probes[seat])!r}).read_text() == "trusted-access-probe"\n'
                    f'for other in {(["/engine", "/input", "/output"] + [f"/bots/{s}" for s in seats if s != seat])!r}:\n'
                    ' try: list(Path(other).iterdir())\n'
                    ' except PermissionError: pass\n'
                    ' else: raise RuntimeError("Unexpected access: " + other)\n'
                )
                result = subprocess.run([sys.executable, '-I', '-c', code], user=uids[seat], group=uids[seat],
                                        extra_groups=[], capture_output=True, text=True, timeout=10)
                if result.returncode:
                    raise RuntimeError(f'Infrastructure access probe failed for {seat}: {result.stderr}')
    finally:
        for path in probes.values():
            path.unlink(missing_ok=True)
    return {'passed': True, 'seats': list(seats), 'private_engine_inputs_outputs_and_opponents': True}


def main():
    sys.path.insert(0, "/engine")
    import run_market

    config = json.loads(Path("/input/task.json").read_text())
    if os.getuid() != 0:
        raise RuntimeError('Trusted evaluation runner must start as root before dropping bot privileges')
    bindings = config["bindings"]
    for seat, actor in bindings.items():
        target = Path("/bots") / seat
        target.mkdir(parents=True)
        with tarfile.open(f"/input/{actor}.tar.gz") as archive:
            archive.extractall(target, filter="data")
        # Git metadata is retained in frozen checkpoints, unnecessary for gameplay.
        shutil.rmtree(target / ".git", ignore_errors=True)
    access = verify_access(run_market, bindings)
    Path('/output/access-check.json').write_text(json.dumps(access))
    args = [
        "--day-seeds-file",
        "/input/seeds.json",
        "--steps",
        str(config["steps"]),
        "--decision-timeout",
        str(config["decision_timeout"]),
        "--isolate-bots",
        "--rng-mode",
        "keyed_v1",
        "--mark",
        "fundamental",
        "--market-params",
        "@/input/market.json",
        "--output",
        "/output/results.json",
    ]
    for seat in bindings:
        args.extend(["--agent", f"{seat}=/bots/{seat}/trader.py"])
    return run_market.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
