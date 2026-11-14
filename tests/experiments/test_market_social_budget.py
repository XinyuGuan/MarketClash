import pytest
import requests

from codeclash.experiments.market_social.budget import BudgetExhausted, BudgetLedger, BudgetLimits, UsageError
from codeclash.experiments.market_social.editor import OpenRouterClient


def test_reserve_reconcile_and_restart(tmp_path):
    limits = BudgetLimits(input_tokens=100, output_tokens=30, calls=2, per_call_output=20, message_output=10)
    ledger = BudgetLedger(tmp_path / "ledger.json", limits)
    index, cap = ledger.reserve(80, 20)
    assert cap == 20
    with pytest.raises(BudgetExhausted):
        ledger.reserve(21, 10)
    ledger.settle(
        index,
        {
            "prompt_tokens": 40,
            "completion_tokens": 5,
            "prompt_tokens_details": {"cached_tokens": 30},
            "completion_tokens_details": {"reasoning_tokens": 4},
        },
    )
    resumed = BudgetLedger(ledger.path, limits)
    assert resumed.totals()["input_tokens"] == 40
    assert resumed.totals()["output_tokens"] == 5
    assert resumed.reserve(60, 100)[1] == 20
    with pytest.raises(BudgetExhausted):
        resumed.reserve(1, 1)


def test_unknown_failed_request_keeps_full_reservation(tmp_path):
    ledger = BudgetLedger(tmp_path / "ledger.json", BudgetLimits())
    index, _ = ledger.reserve(100, 20)
    ledger.fail(index, "timeout")
    assert ledger.totals()["input_tokens"] == 100
    assert ledger.totals()["output_tokens"] == 20
    assert ledger.totals()["uncertain_requests"] == 1


@pytest.mark.parametrize(
    "usage",
    [
        {},
        {"prompt_tokens": -1, "completion_tokens": 1},
        {"prompt_tokens": 101, "completion_tokens": 1},
        {"prompt_tokens": 1, "completion_tokens": 21},
    ],
)
def test_usage_missing_or_exceeding_reservation_stops_run(tmp_path, usage):
    ledger = BudgetLedger(tmp_path / "ledger.json", BudgetLimits())
    index, _ = ledger.reserve(100, 20)
    with pytest.raises(UsageError):
        ledger.settle(index, usage)
    assert BudgetLedger(ledger.path, BudgetLimits()).totals()["uncertain_requests"] == 1


def test_shell_budget_reserves_before_execution(tmp_path):
    ledger = BudgetLedger(tmp_path / "ledger.json", BudgetLimits(shell_seconds=10, command_seconds=6))
    index, timeout = ledger.reserve_shell()
    assert timeout == 6
    ledger.settle_shell(index, 5, 0)
    assert ledger.reserve_shell()[1] == 5
    resumed = BudgetLedger(ledger.path, ledger.limits)
    with pytest.raises(BudgetExhausted):
        resumed.reserve_shell()


class Response:
    status_code = 200

    def json(self):
        return {
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            "choices": [{"message": {"role": "assistant", "content": "hello"}}],
        }


def test_every_http_attempt_is_charged_including_retry(tmp_path):
    ledger = BudgetLedger(tmp_path / "ledger.json", BudgetLimits())
    calls = []

    def transport(url, **kwargs):
        calls.append(kwargs["json"])
        if len(calls) == 1:
            raise requests.Timeout()
        return Response()

    client = OpenRouterClient(
        {"provider": "openrouter", "name": "fixture"}, ledger, tmp_path / "requests", transport=transport
    )
    assert client.complete([{"role": "user", "content": "hello"}], 512)["content"] == "hello"
    assert ledger.totals()["calls"] == 2
    assert ledger.totals()["output_tokens"] == 517
    assert ledger.totals()["uncertain_requests"] == 1
    assert all(p["max_tokens"] == 512 for p in calls)


def test_retries_cannot_exceed_call_budget(tmp_path):
    ledger = BudgetLedger(tmp_path / "ledger.json", BudgetLimits(calls=1))

    def transport(*args, **kwargs):
        raise requests.Timeout()

    client = OpenRouterClient({"provider": "openrouter", "name": "fixture"}, ledger, tmp_path, transport=transport)
    with pytest.raises(BudgetExhausted):
        client.complete([{"role": "user", "content": "hello"}], 512)
    assert ledger.totals()["calls"] == 1


def test_recovery_reconciles_received_usage_without_another_request(tmp_path):
    from codeclash.experiments.market_social.artifacts import atomic_json
    from codeclash.experiments.market_social.editor import CodingEditor

    ledger = BudgetLedger(tmp_path / "ledger.json", BudgetLimits())
    index, _ = ledger.reserve(1000, 512)
    response = {
        "usage": {"prompt_tokens": 50, "completion_tokens": 10},
        "choices": [{"message": {"content": "saved message"}}],
    }
    atomic_json(tmp_path / "requests" / f"response-{index}.json", response)
    editor = CodingEditor(None, tmp_path, {}, "unused")
    assert editor.recover_message(tmp_path, ledger)["text"] == "saved message"
    assert ledger.totals()["calls"] == 1
    assert ledger.totals()["input_tokens"] == 50
    assert ledger.totals()["uncertain_requests"] == 0
