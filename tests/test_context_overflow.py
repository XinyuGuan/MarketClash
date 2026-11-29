import logging
from unittest.mock import MagicMock, patch

import pytest
import requests
from minisweagent.environments.local import LocalEnvironment
from minisweagent.models.openrouter_model import OpenRouterModel

from codeclash.agents.minisweagent import ClashAgent

OVERFLOW = (
    '{"error":{"message":"This endpoint\'s maximum context length is 1048576 tokens. However, you requested '
    'about 1105666 tokens.","code":400}}'
)


def _response(status: int, text: str) -> MagicMock:
    response = MagicMock(status_code=status, text=text)
    response.raise_for_status.side_effect = requests.exceptions.HTTPError(f"{status} Client Error")
    return response


def _agent(model) -> ClashAgent:
    return ClashAgent(
        model,
        LocalEnvironment(),
        logger=logging.getLogger("test"),
        system_template="system",
        instance_template="task",
        step_limit=30,
    )


@pytest.mark.parametrize('overflow', [OVERFLOW,
    'This model configuration accepts at most 1048576 combined input and output tokens. '
    'However, your request has 919303 input tokens and asks for 131072 output tokens '
    '(1050375 tokens total). Please reduce the input length or requested output length.',
    'The total text input size exceeds 8 MB'])
def test_context_overflow_ends_the_turn_without_retrying(monkeypatch, overflow):
    monkeypatch.setenv("MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT", "3")
    model = OpenRouterModel(model_name="test/model")
    with patch("minisweagent.models.openrouter_model.requests.post", return_value=_response(400, overflow)) as post:
        result = _agent(model).run()

    assert result["exit_status"] == "ContextWindowExceeded"
    assert post.call_count == 1


def test_other_api_errors_are_still_retried_and_raised(monkeypatch):
    monkeypatch.setenv("MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT", "2")
    monkeypatch.setattr("tenacity.nap.time.sleep", lambda seconds: None)
    model = OpenRouterModel(model_name="test/model")
    with patch("minisweagent.models.openrouter_model.requests.post", return_value=_response(500, "upstream")) as post:
        with pytest.raises(Exception, match="HTTP 500"):
            _agent(model).run()

    assert post.call_count == 2
