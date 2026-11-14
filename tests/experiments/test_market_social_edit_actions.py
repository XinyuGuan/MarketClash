import json

import pytest

from codeclash.experiments.market_social.editor import parse_edit_action


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ('{"command":"echo hi"}', {"command": "echo hi"}),
        ('I will inspect the files.\n\n{"command":"ls -la"}', {"command": "ls -la"}),
        ('The edit is complete.\n```json\n{"done":true}\n```', {"done": True}),
        ('```json\n{"command":"echo hi"}\n```\nThis checks the environment.', {"command": "echo hi"}),
        (
            "Shell example uses braces.\n" + json.dumps({"command": "printf '%s' '{\"command\":\"nested text\"}'"}),
            {"command": "printf '%s' '{\"command\":\"nested text\"}'"},
        ),
    ],
)
def test_extracts_one_action_despite_explanatory_text(content, expected):
    assert parse_edit_action(content) == expected


@pytest.mark.parametrize(
    "content",
    [
        "",
        '{"command":',
        '{"done":false}',
        '{"command":123}',
        '{"command":"  "}',
        '{"command":"echo hi","done":true}',
        '[{"command":"echo hi"}]',
        'First {"command":"echo first"}\nThen {"command":"echo second"}',
        'Maybe {"done":true}\nActually {"command":"echo hi"}',
        'First {"command":"echo first","done":true}\nThen {"command":"echo second"}',
        'Broken {"command":\nThen {"command":"echo second"}',
    ],
)
def test_rejects_incomplete_invalid_or_ambiguous_actions(content):
    with pytest.raises(ValueError):
        parse_edit_action(content)
