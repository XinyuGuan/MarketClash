import pytest

from codeclash.experiments.market_social.artifacts import InvalidSnapshot, Journal, SnapshotStore, tree_files


def test_full_tree_hash_and_restore_do_not_touch_notes(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "trader.py").write_text("from helper import on_step\n")
    (source / "helper.py").write_text("def on_step(obs): return []\n")
    store = SnapshotStore(tmp_path / "snapshots")
    first = store.capture(source)
    (source / "helper.py").write_text("def on_step(obs): return [{'type':'cancel_all'}]\n")
    second = store.capture(source)
    assert first != second
    notes = tmp_path / "notes.txt"
    notes.write_text("learned from rejected candidate")
    store.materialize(first, source)
    assert store.capture(source) == first
    assert notes.read_text() == "learned from rejected candidate"
    (store.path(first) / "helper.py").write_text("modified")
    with pytest.raises(InvalidSnapshot, match="changed"):
        store.path(first)


def test_symlinks_are_never_read_or_archived(tmp_path):
    (tmp_path / "link").symlink_to("/etc/passwd")
    with pytest.raises(InvalidSnapshot, match="regular"):
        tree_files(tmp_path)


def test_interrupted_stochastic_phase_recovers_without_regeneration(tmp_path):
    journal = Journal(tmp_path)
    calls = []

    def interrupted():
        calls.append(1)
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        journal.once("candidate", interrupted, recover=lambda: {"candidate": "saved"})
    result = journal.once("candidate", interrupted, recover=lambda: {"candidate": "saved"})
    assert result == {"candidate": "saved"}
    assert journal.once("candidate", interrupted) == result
    assert calls == [1]
