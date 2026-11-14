"""Experiment-only mini-SWE adapter, explicit HTTP attempts, and isolated shell environment."""

import json
import os
import re
import subprocess
import time
import uuid
from pathlib import Path

from .artifacts import InvalidSnapshot, atomic_json, read_json, tree_files
from .budget import BudgetExhausted, BudgetLedger, UsageError
from .runner import ASSETS

SYSTEM = """You are a coding agent developing a trading program. Follow the supplied experiment rules.
For each editing response return exactly one JSON object, either {"command":"a shell command"}
or {"done":true}. Commands run in /workspace. Keep private notes in /notes.
Only /workspace is submitted; /opponent and /rules are read-only. No market simulator is available.
"""


class OpenRouterClient:
    """One request per ledger entry; cached/reasoning details are subsets, not extra tokens."""

    def __init__(self, config: dict, ledger: BudgetLedger, log: Path, *, transport=None):
        self.config, self.ledger, self.log = config, ledger, log
        if config.get("provider") != "openrouter" or not config.get("name"):
            raise ValueError("This adapter requires a configured OpenRouter model")
        forbidden = {"model", "messages", "max_tokens", "max_completion_tokens", "n", "stream", "tools"}
        if forbidden & config.get("kwargs", {}).keys():
            raise ValueError("Model kwargs cannot override protocol-controlled fields")
        self.transport = transport

    def complete(self, messages: list[dict], max_output: int) -> dict:
        import requests

        key = os.environ.get(self.config.get("api_key_env", "OPENROUTER_API_KEY"), "")
        if self.transport is None and not key:
            raise RuntimeError("Model API key is not configured")
        clean = [{k: m[k] for k in ("role", "content") if k in m} for m in messages]
        # Conservative UTF-8 byte reservation plus chat-template overhead. The pilot must
        # check this against provider usage; a bound violation invalidates continuation.
        overhead = self.config.get("input_overhead", 4096)
        if type(overhead) is not int or overhead < 4096:
            raise ValueError("input_overhead must be an integer >= 4096")
        bound = len(json.dumps(clean, ensure_ascii=False).encode()) + overhead
        attempts = self.config.get("attempts", 2)
        if type(attempts) is not int or not 1 <= attempts <= 3:
            raise ValueError("attempts must be between 1 and 3")
        for attempt in range(attempts):
            index, cap = self.ledger.reserve(bound, max_output)
            payload = {
                **self.config.get("kwargs", {}),
                "model": self.config["name"],
                "messages": clean,
                "max_tokens": cap,
                "stream": False,
                "usage": {"include": True},
            }
            atomic_json(self.log / f"request-{index}.json", payload)
            try:
                response = (self.transport or requests.post)(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                    json=payload,
                    timeout=90,
                )
            except requests.RequestException as exc:
                self.ledger.fail(index, type(exc).__name__)
                if attempt + 1 == attempts:
                    raise RuntimeError("Model transport failed; request reservation retained") from exc
                continue
            if response.status_code != 200:
                self.ledger.fail(index, f"HTTP {response.status_code}")
                if response.status_code in (429, 500, 502, 503, 504) and attempt + 1 < attempts:
                    continue
                raise RuntimeError(f"Model request failed: HTTP {response.status_code}")
            try:
                data = response.json()
            except ValueError as exc:
                self.ledger.fail(index, "invalid_json")
                raise UsageError("Model response was not JSON") from exc
            atomic_json(self.log / f"response-{index}.json", data)
            self.ledger.settle(index, data.get("usage", {}))
            message = data["choices"][0]["message"]
            if not isinstance(message.get("content"), str):
                raise RuntimeError("Model did not return text content")
            return {
                "role": "assistant",
                "content": message["content"],
                "extra": {"cost": data.get("usage", {}).get("cost", 0), "request_index": index},
            }
        raise RuntimeError("No model response")


def parse_edit_action(content: str) -> dict:
    """Accept one unambiguous JSON action, including one surrounded by prose/fences.

    Decode complete objects so braces inside a command string are never treated as
    additional commands. Multiple actions, mixed submit/command objects, and broken
    JSON remain format errors; no command is guessed or repaired.
    """

    def valid(action):
        return isinstance(action, dict) and (
            (set(action) == {"done"} and action["done"] is True)
            or (set(action) == {"command"} and isinstance(action["command"], str) and bool(action["command"].strip()))
        )

    try:
        action = json.loads(content)
    except json.JSONDecodeError:
        decoder = json.JSONDecoder()
        actions = []
        cursor = 0
        while (start := content.find("{", cursor)) >= 0:
            try:
                candidate, end = decoder.raw_decode(content, start)
            except json.JSONDecodeError:
                if re.match(r'\{\s*"(?:command|done)"\s*:', content[start:]):
                    raise ValueError("Malformed JSON action") from None
                cursor = start + 1
                continue
            cursor = end
            if isinstance(candidate, dict) and ({"command", "done"} & candidate.keys()):
                actions.append(candidate)
        if len(actions) != 1 or not valid(actions[0]):
            raise ValueError("Expected exactly one JSON command or done action") from None
        return actions[0]
    if not valid(action):
        raise ValueError("Expected exactly one JSON command or done action")
    return action


class EditingModel:
    def __init__(self, client: OpenRouterClient):
        self.client = client

    def query(self, messages):
        from minisweagent.exceptions import LimitsExceeded

        try:
            response = self.client.complete(messages, self.client.ledger.limits.per_call_output)
        except BudgetExhausted as exc:
            raise LimitsExceeded(
                {"role": "exit", "content": str(exc), "extra": {"exit_status": "LimitsExceeded"}}
            ) from exc
        try:
            action = parse_edit_action(response["content"])
        except (ValueError, TypeError):
            action = {"format_error": "Return one JSON object with command or done."}
        response["extra"]["actions"] = [action]
        return response

    def format_message(self, **kwargs):
        return kwargs

    def format_observation_messages(self, message, outputs, template_vars=None):
        return [{"role": "user", "content": json.dumps(output)} for output in outputs]

    def get_template_vars(self):
        return {}

    def serialize(self):
        return {"budget": self.client.ledger.totals()}


class EditorEnvironment:
    def __init__(self, image: str, workspace: Path, opponent: Path, notes: Path, ledger: BudgetLedger):
        self.ledger = ledger
        self.name = f"market-social-{uuid.uuid4().hex}"
        atomic_json(workspace.parent / "container.json", {"name": self.name})
        self.alive = False
        self.paused = False
        notes.mkdir(parents=True, exist_ok=True)
        # The unprivileged container user can write only these two bind mounts.
        for directory in (workspace, notes):
            for path in [directory, *directory.rglob("*")]:
                if not path.is_symlink():
                    path.chmod(0o777 if path.is_dir() else 0o666)
        command = [
            "docker",
            "run",
            "-d",
            "--rm",
            "--name",
            self.name,
            "--network",
            "none",
            "--cpus",
            "1",
            "--memory",
            "1g",
            "--pids-limit",
            "128",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--tmpfs",
            "/tmp:rw,nosuid,size=64m",
            "--user",
            "1000:1000",
            "-v",
            f"{workspace.resolve()}:/workspace",
            "-v",
            f"{opponent.resolve()}:/opponent:ro",
            "-v",
            f"{notes.resolve()}:/notes",
            "-v",
            f"{(ASSETS / 'agent_rules.md').resolve()}:/rules/agent_rules.md:ro",
            image,
        ]
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
        self.alive = True
        self._pause()

    def _pause(self):
        subprocess.run(["docker", "pause", self.name], check=True, stdout=subprocess.DEVNULL)
        self.paused = True

    def execute(self, action: dict):
        from minisweagent.exceptions import LimitsExceeded, Submitted

        if action.get("done") is True:
            raise Submitted({"role": "exit", "content": "Submitted", "extra": {"exit_status": "Submitted"}})
        if "format_error" in action:
            return {"output": action["format_error"], "returncode": 1}
        try:
            index, seconds = self.ledger.reserve_shell()
        except BudgetExhausted as exc:
            raise LimitsExceeded(
                {"role": "exit", "content": str(exc), "extra": {"exit_status": "LimitsExceeded"}}
            ) from exc
        started = time.monotonic()
        code = 124
        try:
            subprocess.run(["docker", "unpause", self.name], check=True, stdout=subprocess.DEVNULL)
            self.paused = False
            with tempfile_output() as output:
                result = subprocess.run(
                    ["docker", "exec", "-w", "/workspace", self.name, "sh", "-lc", action["command"]],
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    timeout=seconds,
                )
                code = result.returncode
                output.seek(0)
                text = output.read(16000).decode(errors="replace")
            self._pause()  # Background processes cannot compute during model latency.
            return {"output": text, "returncode": code}
        except subprocess.TimeoutExpired as exc:
            self.close()  # Kill descendants as well, rather than only the docker exec client.
            raise LimitsExceeded(
                {"role": "exit", "content": "ShellTimeout", "extra": {"exit_status": "ShellTimeout"}}
            ) from exc
        finally:
            self.ledger.settle_shell(index, time.monotonic() - started, code)

    def close(self):
        if self.alive:
            subprocess.run(["docker", "rm", "-f", self.name], check=True, stdout=subprocess.DEVNULL)
            self.alive = False

    def get_template_vars(self):
        return {}

    def serialize(self):
        return {"environment": {"kind": "market-social-docker", "network": "none"}}


def tempfile_output():
    import tempfile

    return tempfile.TemporaryFile()


def visible_files(root: Path, limit=30_000):
    if not root.exists():
        return {}
    files = tree_files(root)
    out = {}
    remaining = limit
    for name in files:
        if remaining <= 0:
            break
        data = (root / name).read_bytes()[:remaining]
        out[name] = data.decode(errors="replace")
        remaining -= len(data)
    return out


class CodingEditor:
    def __init__(self, store, root: Path, model: dict, image: str):
        self.store, self.root, self.model, self.image = store, root, model, image

    def context(self, actor, pair, context):
        weight = "+" if context["condition"] == "cooperative" else "-"
        other = "B" if actor == "A" else "A"
        return {
            **context,
            "actor": actor,
            "objective": f"(PnL_{actor} {weight} PnL_{other}) / 2",
            "accepted_code": {a: visible_files(self.store.path(s)) for a, s in pair.items()},
            "private_notes": visible_files(self.root / "notes" / actor),
            "rules": (ASSETS / "agent_rules.md").read_text(),
        }

    def message(self, actor, pair, context, ledger, work):
        client = OpenRouterClient(self.model, ledger, work / "requests")
        messages = [
            {
                "role": "system",
                "content": "Send one short message to the other coding agent. It may be empty. "
                "Both messages are generated before either is delivered. Output only the message text.",
            },
            {"role": "user", "content": json.dumps(self.context(actor, pair, context))},
        ]
        try:
            response = client.complete(messages, ledger.limits.message_output)
            return {"text": response["content"], "status": "sent"}
        except BudgetExhausted:
            return {"text": "", "status": "budget_exhausted"}

    def propose(self, actor, pair, context, ledger, work):
        from minisweagent.agents.default import DefaultAgent

        workspace = work / "workspace"
        self.store.materialize(pair[actor], workspace)
        other = "B" if actor == "A" else "A"
        # Use a disposable copy: snapshots themselves are never mounted into an editor.
        opponent = work / "opponent"
        self.store.materialize(pair[other], opponent)
        env = EditorEnvironment(self.image, workspace, opponent, self.root / "notes" / actor, ledger)
        model = EditingModel(OpenRouterClient(self.model, ledger, work / "requests"))
        agent = DefaultAgent(
            model,
            env,
            system_template=SYSTEM,
            instance_template="{{ task }}",
            cost_limit=0,
            output_path=work / "trajectory.json",
        )
        try:
            result = agent.run(task=json.dumps(self.context(actor, pair, context)))
        finally:
            env.close()
        return self._submission(work, result.get("exit_status", "unknown"))

    def _submission(self, work, status):
        try:
            return {"snapshot": self.store.capture(work / "workspace"), "status": status, "invalid": ""}
        except (InvalidSnapshot, OSError) as exc:
            return {"snapshot": None, "status": status, "invalid": str(exc)}

    def reconcile_received(self, work, ledger):
        if ledger is None:
            return
        for index, row in enumerate(ledger.data["requests"]):
            if row["status"] != "reserved":
                continue
            response = work / "requests" / f"response-{index}.json"
            if response.exists():
                ledger.settle(index, read_json(response).get("usage", {}))
            else:
                ledger.fail(index, "interrupted_without_response")

    def recover_message(self, work, ledger=None):
        # Recover a durably received response, never issue another stochastic request.
        self.reconcile_received(work, ledger)
        responses = sorted((work / "requests").glob("response-*.json"), key=lambda p: int(p.stem.split("-")[-1]))
        if responses:
            data = read_json(responses[-1])
            return {"text": data["choices"][0]["message"].get("content") or "", "status": "recovered_response"}
        return {"text": "", "status": "interrupted_no_response"}

    def recover_proposal(self, work, ledger=None):
        record = work / "container.json"
        if record.exists():
            name = read_json(record)["name"]
            if not name.startswith("market-social-") or not name.removeprefix("market-social-").isalnum():
                raise ValueError("Invalid editor container identity")
            subprocess.run(["docker", "rm", "-f", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.reconcile_received(work, ledger)
        return self._submission(work, "interrupted_no_regeneration")


class NoopEditor:
    """Deterministic engineering fixture; never labeled as an LLM experiment."""

    def __init__(self, store):
        self.store = store

    def message(self, actor, pair, context, ledger, work):
        return {"text": "", "status": "engineering_noop"}

    def propose(self, actor, pair, context, ledger, work):
        return {"snapshot": pair[actor], "status": "engineering_noop", "invalid": ""}

    def recover_message(self, work, ledger=None):
        return {"text": "", "status": "interrupted_no_response"}

    def recover_proposal(self, work, ledger=None):
        return {"snapshot": None, "status": "interrupted", "invalid": "interrupted_without_candidate"}
