"""Content-addressed submissions and atomic, at-most-once phase journals."""

import contextlib
import errno
import fcntl
import hashlib
import json
import os
import shutil
import stat
import tempfile
from pathlib import Path


class InvalidSnapshot(ValueError):
    pass


def digest(value) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text())


def atomic_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(name).unlink(missing_ok=True)


@contextlib.contextmanager
def exclusive(directory: Path, *, wait=False):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".lock").open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError as exc:
            raise RuntimeError(f"Another process owns {directory}") from exc
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def tree_files(root: Path, *, max_bytes=10_000_000) -> dict[str, str]:
    """Never follow generated symlinks or read devices/FIFOs. Hash every submitted file."""
    if root.is_symlink() or not root.is_dir():
        raise InvalidSnapshot("Submission must be a real directory")
    files = {}
    size = 0
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if any(part in (".git", "__pycache__", ".pytest_cache") for part in relative.parts):
            continue
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode):
            raise InvalidSnapshot(f"Not a regular file: {relative}")
        size += path.stat().st_size
        if size > max_bytes:
            raise InvalidSnapshot("Submission exceeds file budget")
        files[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


class SnapshotStore:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def capture(self, source: Path) -> str:
        files = tree_files(source)
        if "trader.py" not in files:
            raise InvalidSnapshot("Missing trader.py")
        key = digest(files)
        target = self.root / key
        if target.exists():
            self.path(key)
            return key
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            stage = Path(tmp) / "tree"
            stage.mkdir()
            for name in files:
                dst = stage / name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / name, dst)
            if tree_files(stage) != files:
                raise InvalidSnapshot("Submission changed while copying")
            try:
                stage.rename(target)
            except OSError as exc:
                # Another independent run can submit the same content concurrently.
                if exc.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                    raise
                self.path(key)
        return key

    def path(self, key: str) -> Path:
        if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
            raise InvalidSnapshot("Invalid snapshot identifier")
        path = self.root / key
        if digest(tree_files(path)) != key:
            raise InvalidSnapshot(f"Snapshot changed: {key}")
        return path

    def materialize(self, key: str, target: Path):
        source = self.path(key)
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target)


class Journal:
    def __init__(self, root: Path):
        self.root = root

    def once(self, key: str, action, *, recover=None):
        path = self.root / f"{key}.json"
        if path.exists():
            return read_json(path)
        pending = path.with_suffix(".pending")
        if pending.exists() and recover is not None:
            result = recover()
        else:
            atomic_json(pending, {"phase": key})
            result = action()
        atomic_json(path, result)
        pending.unlink(missing_ok=True)
        return result
