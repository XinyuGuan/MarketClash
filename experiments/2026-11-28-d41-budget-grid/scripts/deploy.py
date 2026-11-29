"""Deploy only experiment source and an authentication-only key to the chosen server."""

import argparse
import io
import os
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REMOTE = "/opt/marketclash-generalization"
KNOWN_HOSTS = "/var/folders/_8/ggz52bvn1wg1fv75dbnxrkm00000gn/T/market-capacity-known-hosts-a0etfl89"
SSH = [
    "ssh",
    "-T",
    "-o",
    "BatchMode=yes",
    "-o",
    "StrictHostKeyChecking=yes",
    "-o",
    f"UserKnownHostsFile={KNOWN_HOSTS}",
    "do-cloud",
]


def remote(command, payload=None):
    subprocess.run([*SSH, command], input=payload, check=True)


def sync():
    buf = io.BytesIO()
    paths = [
        ROOT / "codeclash",
        ROOT / "configs/mini/default.yaml",
        ROOT / "configs/mini/market_generalization.yaml",
        ROOT / "configs/mini/litellm_custom_model_config.yaml",
        ROOT / "pyproject.toml",
        ROOT / "README.md",
        ROOT / "LICENSE",
        ROOT / "docs/plans/code-adaptation-generalization-design.json",
        ROOT / "docs/plans/code-adaptation-generalization-markets.json",
        ROOT / "tests/experiments/test_market_generalization.py",
    ]
    with tarfile.open(fileobj=buf, mode="w:gz") as archive:
        for path in paths:
            for p in sorted(path.rglob("*")) if path.is_dir() else [path]:
                if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                    archive.add(p, arcname=str(p.relative_to(ROOT)), recursive=False)
    remote(f"mkdir -p {REMOTE}/source && tar -xzf - -C {REMOTE}/source", buf.getvalue())
    print("Source synchronized; no repository history, prior experiments or credentials in source bundle.")


def credential():
    value = os.environ["OPENROUTER_API_KEY"]
    if "\n" in value or "\r" in value:
        raise ValueError("Invalid key encoding")
    remote(f"umask 077 && cat > {REMOTE}/credentials.env", f"OPENROUTER_API_KEY={value}\n".encode())
    print("Authentication configured (key value not printed or included in agent environments).")


def service(workers, sims, stage):
    data = "timing-pilot" if stage == "timing" else "data"
    name = "marketclash-d41-timing" if stage == "timing" else "marketclash-d41-grid"
    entrypoint = (
        f"codeclash.experiments.market_generalization.train run --root {REMOTE}/{data} "
        f"--workers {workers} --sim-workers {sims} --model-concurrency 4"
        if stage == "timing"
        else f"codeclash.experiments.market_generalization.launch_queue --base {REMOTE}"
    )
    unit = f"""[Unit]
Description=MarketClash D41 budget grid native training
After=docker.service network-online.target
Requires=docker.service

[Service]
Type=simple
WorkingDirectory={REMOTE}/source
EnvironmentFile={REMOTE}/credentials.env
Environment=PYTHONUNBUFFERED=1
Environment=MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT=2
ExecStart={REMOTE}/venv/bin/python -m {entrypoint}
Restart=no
KillMode=process
StandardOutput=append:{REMOTE}/{name}.log
StandardError=append:{REMOTE}/{name}.log

[Install]
WantedBy=multi-user.target
"""
    remote(f"cat > /etc/systemd/system/{name}.service", unit.encode())
    remote(f"systemctl daemon-reload && systemctl start {name}.service && systemctl is-active {name}.service")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["sync", "credential", "service"])
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--sim-workers", type=int, default=8)
    p.add_argument("--stage", choices=["timing", "grid"], default="grid")
    a = p.parse_args()
    if a.action == "sync":
        sync()
    elif a.action == "credential":
        credential()
    else:
        service(a.workers, a.sim_workers, a.stage)
