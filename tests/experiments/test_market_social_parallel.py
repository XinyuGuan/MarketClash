import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from codeclash.experiments.market_social.artifacts import SnapshotStore
from codeclash.experiments.market_social.evaluation import evaluate
from codeclash.experiments.market_social.experiment import develop, freeze
from codeclash.experiments.market_social.protocol import Scenario
from codeclash.experiments.market_social.runner import TrustedRunner, engine_hash
from codeclash.experiments.market_social.scheduling import ordered_map


def test_bounded_scheduler_overlaps_jobs_but_preserves_input_order():
    barrier = threading.Barrier(2)
    active = 0
    peak = 0
    lock = threading.Lock()

    def run(index):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        barrier.wait(timeout=5)
        time.sleep(0.01 if index % 2 else 0.03)
        with lock:
            active -= 1
        return index

    assert ordered_map(run, range(4), 2) == list(range(4))
    assert peak == 2


def test_simultaneous_identical_snapshots_are_published_once(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source.mkdir()
    (source / "trader.py").write_text("def on_step(obs): return []\n")
    store = SnapshotStore(tmp_path / "snapshots")
    barrier = threading.Barrier(2)
    original = Path.rename

    def overlap(path, target):
        if path.name == "tree":
            barrier.wait(timeout=5)
        return original(path, target)

    monkeypatch.setattr(Path, "rename", overlap)
    with ThreadPoolExecutor(max_workers=2) as pool:
        keys = list(pool.map(lambda _: store.capture(source), range(2)))
    assert keys[0] == keys[1] and store.path(keys[0]).is_dir()


def test_shared_cache_executes_identical_validation_and_market_only_once(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source.mkdir()
    (source / "trader.py").write_text("def on_step(obs): return []\n")
    store = SnapshotStore(tmp_path / "snapshots")
    snapshot = store.capture(source)
    runners = [
        TrustedRunner(
            store,
            tmp_path / "cache",
            Scenario(steps=3),
            image="fixture",
            expected_engine=engine_hash(),
            local_test=True,
        )
        for _ in range(2)
    ]
    calls = []
    original = TrustedRunner._execute

    def counted(self, batch, args, *, validator=False):
        calls.append(validator)
        time.sleep(0.05)
        return original(self, batch, args, validator=validator)

    monkeypatch.setattr(TrustedRunner, "_execute", counted)
    barrier = threading.Barrier(2)

    def run(runner):
        barrier.wait(timeout=5)
        assert runner.validate(snapshot) == ""
        return runner.evaluate({"A": snapshot, "B": snapshot}, [19, 37])

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, runners))
    assert sorted(calls) == [False, True]
    assert results[0]["days"] == results[1]["days"]
    assert sorted(r["cache_hit"] for r in results) == [False, True]
    assert not list((tmp_path / "cache").glob("*/interrupted-*"))


def test_parallel_blocks_match_serial_pipeline_and_resume(tmp_path):
    reports = []
    for workers in (1, 2):
        root = tmp_path / str(workers)
        freeze(
            root,
            {
                "blocks": 2,
                "rounds": 1,
                "development_days": 1,
                "test_days": 1,
                "scenario": {"steps": 3},
                "workers": workers,
            },
            engineering=True,
            local_test=True,
        )
        final = develop(root)
        assert len(final["runs"]) == 4
        assert develop(root) == final
        report = evaluate(root)
        assert evaluate(root) == report
        reports.append(report)
    for metric in ("G", "I", "n_blocks"):
        assert reports[0][metric] == reports[1][metric]
    for report in reports:
        assert all(not any(s["failures"].values()) for s in report["scores"])


@pytest.mark.parametrize("workers", [0, -1, True, 1.5])
def test_freeze_rejects_invalid_worker_count(tmp_path, workers):
    with pytest.raises(ValueError, match="workers"):
        freeze(tmp_path, {"workers": workers}, engineering=True, local_test=True)
