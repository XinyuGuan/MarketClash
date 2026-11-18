"""Verify downloaded experiment assets against the committed SHA-256 manifest."""

import argparse
import hashlib
import json
from pathlib import Path


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", nargs="*", help="Experiment directory names; default: all")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    available = {p.parent.name: p.parent for p in root.glob("*/archive.json")}
    names = args.experiment or sorted(available)
    if not names:
        parser.error("No experiment manifests found")
    errors = []
    for name in names:
        if name not in available:
            parser.error(f"Unknown experiment: {name}")
        folder = available[name]
        manifest = json.loads((folder / "archive.json").read_text())
        for asset in manifest["assets"]:
            path = folder / "archives" / asset["name"]
            if not path.is_file():
                errors.append(f"Missing: {path}")
            elif path.stat().st_size != asset["bytes"] or digest(path) != asset["sha256"]:
                errors.append(f"Checksum mismatch: {path}")
            else:
                print(f"OK {name}/{asset['name']}")
        if manifest["missing"]:
            print(f"{name}: historical missing items remain: {', '.join(manifest['missing'])}")
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    main()
