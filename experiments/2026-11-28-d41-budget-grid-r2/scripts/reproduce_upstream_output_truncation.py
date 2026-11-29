"""Offline reproduction against a clean CodeClash checkout; no Docker or model calls.

Run with mini-SWE-agent 2.4.2 installed:
    python reproduce_upstream_output_truncation.py --source-root /path/to/CodeClash
"""
import argparse
import contextlib
import io
import json
import logging
import os
from pathlib import Path
import shlex
import socket
import sys
from unittest.mock import patch


def text_content(content):
    if isinstance(content, str):
        return content
    return "".join(x.get("text", "") for x in content)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.source_root.resolve()
    sys.path.insert(0, str(root))
    os.environ["MSWEA_SILENT_STARTUP"] = "1"
    os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"

    import yaml
    import minisweagent
    from codeclash.agents.minisweagent import ClashAgent
    from codeclash.utils.yaml_utils import resolve_includes
    from minisweagent.environments.local import LocalEnvironment
    from minisweagent.models import get_model

    assert Path(sys.modules[ClashAgent.__module__].__file__).resolve().is_relative_to(root)
    cli_config = yaml.safe_load((Path(minisweagent.__file__).parent / "config/mini.yaml").read_text())
    examples = [
        ("configs/pvp/BattleSnake__claude-sonnet-4-20250514__qwen3-coder-plus-2025-09-23__r15__s1000.yaml", 1),
        ("configs/ladder/battlesnake.yaml", 0),
    ]
    report = {"mini_swe_agent": minisweagent.__version__, "cases": [], "network_calls": 0}
    for relative, player_index in examples:
        resolved = yaml.safe_load(resolve_includes((root / relative).read_text(), base_dir=root / "configs"))
        player = (resolved["players"][player_index] if "players" in resolved else resolved["player"])["config"]
        for control, size in [(False, 20_000), (True, 20_000), (False, 9 * 1024 * 1024)]:
            model_config = dict(player["model"])
            if control:
                model_config["observation_template"] = cli_config["model"]["observation_template"]
            with patch.object(socket.socket, "connect", side_effect=AssertionError("Network forbidden")) as connect:
                with contextlib.redirect_stdout(io.StringIO()):
                    model = get_model(config=model_config)
                logger = logging.getLogger("offline-observation-check")
                logger.disabled = True
                agent = ClashAgent(model, LocalEnvironment(cwd=str(root)), logger=logger, **player["agent"])
                command = shlex.join([sys.executable, "-c", f"print('X' * {size}, end='')"])
                agent.execute_actions({"role": "assistant", "content": "", "extra": {"actions": [
                    {"command": command, "tool_call_id": "offline-output-probe"}
                ]}})
                message = model._prepare_messages_for_api(agent.messages)[-1]
                payload = text_content(message["content"])
                retained = payload.count("X")
                expected = 10_000 if control else size
                assert retained == expected, (relative, control, retained, expected)
                assert "extra" not in message
                connect.assert_not_called()
            report["cases"].append({
                "config": relative, "player_index": player_index,
                "model_class": type(model).__name__, "control_with_shipped_template": control,
                "terminal_payload_characters": size, "api_message_payload_characters": retained,
                "api_message_utf8_bytes": len(payload.encode()),
            })
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
