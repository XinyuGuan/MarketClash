import copy

from codeclash.experiments.market_social.artifacts import SnapshotStore, digest
from codeclash.experiments.market_social.budget import BudgetLimits
from codeclash.experiments.market_social.controller import Controller
from codeclash.experiments.market_social.editor import NoopEditor


class Runner:
    def __init__(self, values):
        self.values = values
        self.calls = []

    def validate(self, snapshot):
        return "invalid" if snapshot == "invalid" else ""

    def evaluate(self, pair, days):
        self.calls.append(dict(pair))
        a, b = self.values.get(tuple(pair.values()), (10, 10))
        return {
            "cache_key": digest([pair, days]),
            "day_seeds": days,
            "scenario": {},
            "days": [
                {"bots": {actor: {"pnl_ticks": value, "final_position": 0} for actor, value in (("A", a), ("B", b))}}
                for _ in days
            ],
        }


class Editor(NoopEditor):
    def __init__(self, store, candidates):
        super().__init__(store)
        self.candidates = candidates
        self.contexts = []

    def message(self, actor, pair, context, ledger, work):
        self.contexts.append(("message", actor, copy.deepcopy(pair), copy.deepcopy(context)))
        return {"text": actor, "status": "sent"}

    def propose(self, actor, pair, context, ledger, work):
        self.contexts.append(("edit", actor, copy.deepcopy(pair), copy.deepcopy(context)))
        return {"snapshot": self.candidates[actor], "invalid": "", "status": "submitted"}


def fixture(tmp_path, condition):
    source = tmp_path / "source"
    source.mkdir()
    store = SnapshotStore(tmp_path / "snapshots")
    keys = []
    for i in range(3):
        (source / "trader.py").write_text(f"# {i}\ndef on_step(obs): return []\n")
        keys.append(store.capture(source))
    old, a, b = keys
    runner = Runner({(old, old): (10, 10), (a, old): (12, 14), (a, b): (15, 15), (old, b): (11, 12)})
    editor = Editor(store, {"A": a, "B": b})
    controller = Controller(
        tmp_path / "run",
        store,
        runner,
        editor,
        starter=old,
        condition=condition,
        block=0,
        days={"1": [1, 2]},
        limits=BudgetLimits(),
        experiment_id="test",
    )
    return controller, runner, editor, keys


def test_second_actor_reads_accepted_first_candidate_and_same_days(tmp_path):
    controller, runner, editor, (old, a, b) = fixture(tmp_path, "cooperative")
    result = controller.run()
    assert result["final"] == {"A": a, "B": b}
    assert result["logical_evaluation_slots"] == 4
    assert len(runner.calls) == 4
    messages = [row for row in editor.contexts if row[0] == "message"]
    assert all(row[2] == {"A": old, "B": old} and "messages" not in row[3] for row in messages)
    assert editor.contexts[-1][2] == {"A": a, "B": old}
    assert editor.contexts[-1][3]["messages"]["A"]["text"] == "A"
    calls = len(editor.contexts)
    assert controller.run() == result
    assert len(editor.contexts) == calls


def test_rejection_restores_old_pair_before_second_edit(tmp_path):
    controller, _, editor, (old, a, b) = fixture(tmp_path, "relative")
    result = controller.run()
    assert not result["rounds"][0]["decisions"][0]["accepted"]
    assert editor.contexts[-1][2] == {"A": old, "B": old}
    assert result["final"] == {"A": old, "B": b}


def test_invalid_submission_consumes_opportunity_without_trial(tmp_path):
    controller, runner, editor, (old, _, b) = fixture(tmp_path, "cooperative")
    editor.candidates["A"] = "invalid"
    result = controller.run()
    assert result["submissions"] == 2
    assert len(runner.calls) == 3
    assert result["final"] == {"A": old, "B": b}
    assert result["rounds"][0]["slots"][1]["skipped"] == "invalid"


def test_resume_after_candidate_received_does_not_regenerate(tmp_path):
    import pytest

    controller, runner, editor, _ = fixture(tmp_path, "cooperative")
    validate = runner.validate
    counter = []

    def interrupt_once(snapshot):
        if not counter:
            counter.append(1)
            raise KeyboardInterrupt()
        return validate(snapshot)

    runner.validate = interrupt_once
    with pytest.raises(KeyboardInterrupt):
        controller.run()
    result = controller.run()
    assert result["submissions"] == 2
    assert len([row for row in editor.contexts if row[0] == "edit" and row[1] == "A"]) == 1
    assert len([row for row in editor.contexts if row[0] == "message"]) == 2
