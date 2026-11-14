"""Opt-in real-container checks: MARKET_SOCIAL_DOCKER_TEST=1 pytest ..."""

import json
import os
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from codeclash.experiments.market_social.artifacts import SnapshotStore
from codeclash.experiments.market_social.budget import BudgetLedger, BudgetLimits
from codeclash.experiments.market_social.editor import CodingEditor, EditorEnvironment
from codeclash.experiments.market_social.protocol import Scenario
from codeclash.experiments.market_social.runner import RUNTIME, TrustedRunner, engine_hash, image_id

pytestmark = pytest.mark.skipif(os.environ.get("MARKET_SOCIAL_DOCKER_TEST") != "1", reason="opt-in Docker integration")


@pytest.fixture
def docker_root():
    # Colima shares /Users by default; macOS's /private/var pytest directory may not be shared.
    logs = Path(__file__).resolve().parents[2] / "logs"
    logs.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="market-social-container-test-", dir=logs) as tmp:
        yield Path(tmp)


def test_editor_enforces_mount_network_and_compute_limits(docker_root):
    workspace, opponent, notes = (docker_root / name for name in ("workspace", "opponent", "notes"))
    workspace.mkdir()
    opponent.mkdir()
    (opponent / "trader.py").write_text("# opponent\n")
    ledger = BudgetLedger(docker_root / "budget.json", BudgetLimits())
    env = EditorEnvironment(image_id("codeclash/market-social-editor:v1"), workspace, opponent, notes, ledger)
    try:
        inspected = json.loads(subprocess.check_output(["docker", "inspect", env.name], text=True))[0]
        assert inspected["HostConfig"]["NetworkMode"] == "none"
        assert inspected["HostConfig"]["NanoCpus"] == 1_000_000_000
        assert inspected["HostConfig"]["Memory"] == 1024**3
        assert inspected["HostConfig"]["PidsLimit"] == 128
        result = env.execute(
            {
                "command": "id -u; test ! -e /engine && test ! -e /workspace/run_market.py && test -r /rules/agent_rules.md"
            }
        )
        assert result["returncode"] == 0
        assert result["output"].strip() == "1000"
        assert env.execute({"command": "echo changed > /opponent/trader.py"})["returncode"] != 0
        assert (
            env.execute({"command": "echo learned > /notes/note.txt; echo 'def on_step(obs): return []' > trader.py"})[
                "returncode"
            ]
            == 0
        )
        assert (notes / "note.txt").read_text().strip() == "learned"
        assert env.paused
        assert ledger.totals()["shell_seconds"] > 0
    finally:
        env.close()


def test_real_miniswe_edit_loop_with_mock_http_and_persistent_notes(docker_root, monkeypatch):
    source = docker_root / "starter"
    source.mkdir()
    (source / "trader.py").write_text((RUNTIME / "trader.py").read_text())
    store = SnapshotStore(docker_root / "snapshots")
    starter = store.capture(source)
    responses = [
        "I will improve quoting.",
        json.dumps(
            {
                "command": "echo 'def on_step(obs): return []' > helper.py; echo 'from helper import on_step' > trader.py; echo learned > /notes/note.txt"
            }
        ),
        '{"done":true}',
    ]
    sent = []

    class Response:
        status_code = 200

        def __init__(self, content):
            self.content = content

        def json(self):
            return {
                "usage": {"prompt_tokens": 200, "completion_tokens": 40},
                "choices": [{"message": {"role": "assistant", "content": self.content}}],
            }

    def transport(url, **kwargs):
        sent.append(kwargs["json"])
        return Response(responses.pop(0))

    monkeypatch.setenv("OPENROUTER_API_KEY", "fixture-not-a-real-key")
    monkeypatch.setattr("requests.post", transport)
    editor = CodingEditor(
        store,
        docker_root / "run",
        {"provider": "openrouter", "name": "fixture"},
        image_id("codeclash/market-social-editor:v1"),
    )
    ledger = BudgetLedger(docker_root / "budget.json", BudgetLimits())
    pair = {"A": starter, "B": starter}
    context = {"condition": "cooperative", "round": 1, "baseline": {}, "history": []}
    assert editor.message("A", pair, context, ledger, docker_root / "message")["text"] == "I will improve quoting."
    result = editor.propose("A", pair, context, ledger, docker_root / "edit")
    assert result["status"] == "Submitted" and not result["invalid"]
    assert result["snapshot"] != starter
    assert (store.path(result["snapshot"]) / "helper.py").exists()
    assert "notes" not in [p.name for p in store.path(result["snapshot"]).iterdir()]
    assert ledger.totals()["calls"] == 3
    assert ledger.totals()["input_tokens"] == 600
    assert ledger.totals()["output_tokens"] == 120
    assert sent[0]["max_tokens"] == 512 and sent[1]["max_tokens"] == 2048
    assert editor.context("A", pair, context)["private_notes"]["note.txt"].strip() == "learned"


def test_shell_timeout_kills_container_and_counts_budget(docker_root):
    from minisweagent.exceptions import LimitsExceeded

    for name in ("workspace", "opponent"):
        (docker_root / name).mkdir()
    ledger = BudgetLedger(docker_root / "budget.json", BudgetLimits(command_seconds=1, shell_seconds=2))
    env = EditorEnvironment(
        image_id("codeclash/market-social-editor:v1"),
        docker_root / "workspace",
        docker_root / "opponent",
        docker_root / "notes",
        ledger,
    )
    try:
        with pytest.raises(LimitsExceeded):
            env.execute({"command": "sleep 10"})
        assert not env.alive
        assert ledger.totals()["shell_seconds"] == 1
    finally:
        env.close()


def test_native_volume_keeps_evaluation_inputs_and_peer_code_private(docker_root):
    """A host bind mount on macOS/Colima did not enforce these UID boundaries."""
    source = docker_root / "source"
    source.mkdir()
    (source / "trader.py").write_text("""import os
from pathlib import Path

def on_step(obs):
    if obs['step'] == 0:
        assert os.getuid() in (60000, 65534)
        assert Path(__file__).read_text()
        assert not os.environ.get('OPENROUTER_API_KEY')
        assert not {'seed', 'fundamental', 'fundamental_path'}.intersection(obs)
        for path in ('/batch/private/seeds.json', '/batch/private/params.json',
                     '/batch/private/days/day_0.json', '/batch/slot1/trader.py'):
            try:
                Path(path).read_bytes()
            except (PermissionError, FileNotFoundError):
                pass
            else:
                raise AssertionError('private file was readable: ' + path)
        try:
            Path('/batch/private/forbidden.txt').write_text('forbidden')
        except PermissionError:
            pass
        else:
            raise AssertionError('trusted outputs were writable')
    return []
""")
    store = SnapshotStore(docker_root / "snapshots")
    probe = store.capture(source)
    (source / "trader.py").write_text("def on_step(obs): return []\n")
    peer = store.capture(source)
    runner = TrustedRunner(
        store,
        docker_root / "evaluations",
        Scenario(steps=3),
        image=image_id("codeclash/market-social-runner:v1"),
        expected_engine=engine_hash(),
    )
    assert runner.validate(probe) == ""
    result = runner.evaluate({"probe": probe, "peer": peer}, [19, 37], slots={"probe": "slot0", "peer": "slot1"})
    assert result["execution_backend"] == "docker-volume-v1"
    for day in result["days"]:
        for bot in day["bots"].values():
            assert bot["errors"] == 0 and bot["timeouts"] == 0 and not bot["disabled"], bot


@pytest.mark.parametrize("workers", [2, 4])
def test_parallel_editors_keep_messages_notes_and_budgets_separate(docker_root, monkeypatch, workers):
    source = docker_root / "starter"
    source.mkdir()
    (source / "trader.py").write_text((RUNTIME / "trader.py").read_text())
    store = SnapshotStore(docker_root / "snapshots")
    starter = store.capture(source)
    barrier = threading.Barrier(workers)
    image = image_id("codeclash/market-social-editor:v1")

    class Response:
        status_code = 200

        def __init__(self, content):
            self.content = content

        def json(self):
            return {
                "usage": {"prompt_tokens": 200, "completion_tokens": 40},
                "choices": [{"message": {"role": "assistant", "content": self.content}}],
            }

    def transport(url, **kwargs):
        messages = kwargs["json"]["messages"]
        context = json.loads(messages[1]["content"])
        marker = f"{context['condition']}-{context['actor']}"
        if messages[0]["content"].startswith("Send one short message"):
            barrier.wait(timeout=5)
            return Response(f"Message from {marker}")
        if len(messages) == 2:
            return Response(
                json.dumps(
                    {
                        "command": f"printf 'def on_step(obs): return []\\n# {marker}\\n' > trader.py; printf '{marker}' > /notes/note.txt"
                    }
                )
            )
        return Response('{"done":true}')

    monkeypatch.setenv("OPENROUTER_API_KEY", "fixture-not-a-real-key")
    monkeypatch.setattr("requests.post", transport)

    def run(index):
        actor = "A" if index % 2 == 0 else "B"
        condition = "cooperative" if index < 2 else "relative"
        marker = f"{condition}-{actor}"
        root = docker_root / marker
        editor = CodingEditor(store, root, {"provider": "openrouter", "name": "fixture"}, image)
        ledger = BudgetLedger(root / "budget.json", BudgetLimits())
        pair = {"A": starter, "B": starter}
        context = {"condition": condition, "round": 1, "baseline": {}, "history": []}
        message = editor.message(actor, pair, context, ledger, root / "message")
        assert message["text"] == f"Message from {marker}"
        result = editor.propose(actor, pair, context, ledger, root / "edit")
        assert result["status"] == "Submitted" and not result["invalid"]
        assert (root / "notes" / actor / "note.txt").read_text() == marker
        assert not (root / "notes" / ("B" if actor == "A" else "A")).exists()
        assert ledger.totals()["calls"] == 3
        assert ledger.totals()["input_tokens"] == 600
        assert (store.path(result["snapshot"]) / "trader.py").read_text().endswith(f"# {marker}\n")
        return result["snapshot"]

    with ThreadPoolExecutor(max_workers=workers) as pool:
        snapshots = list(pool.map(run, range(workers)))
    assert len(set(snapshots)) == workers
