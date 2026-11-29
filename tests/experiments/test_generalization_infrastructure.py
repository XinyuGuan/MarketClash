import json
from unittest.mock import Mock, patch

import pytest
from minisweagent.models.openrouter_model import OpenRouterModel, OpenRouterAPIError

from codeclash.experiments.market_generalization.infrastructure import validate_response
from codeclash.experiments.market_generalization.train import Scheduler, validate_initial_execution
from codeclash import REPO_DIR


def completion():
    return {'choices': [{'message': {'role': 'assistant', 'content': None, 'tool_calls': [
        {'id': 'test', 'type': 'function', 'function': {'name': 'bash', 'arguments': json.dumps({'command': 'true'})}}
    ]}}], 'usage': {'cost': 0.02}}


@pytest.mark.parametrize('error', [
    {'error': {'code': 502, 'message': 'Provider failed'}},
    {'choices': [{'error': {'code': 502, 'message': 'Provider failed'}}]},
    {'id': 'invalid', 'usage': {}},
])
def test_http_200_error_retries_before_cost_hook(monkeypatch, error):
    monkeypatch.setenv('MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT', '2')
    monkeypatch.setattr('tenacity.nap.time.sleep', lambda seconds: None)
    model = OpenRouterModel(model_name='test/model')
    original = model._query
    model._query = lambda *a, **k: validate_response(original(*a, **k))
    responses = [Mock(json=Mock(return_value=d)) for d in (error, completion())]
    with patch('minisweagent.models.openrouter_model.requests.post', side_effect=responses) as post:
        message = model.query([])
    assert post.call_count == 2
    assert message['extra']['cost'] == 0.02


def test_real_completion_without_cost_still_fails():
    response = completion()
    response['usage'] = {}
    model = OpenRouterModel(model_name='test/model')
    model._query = lambda *a, **k: validate_response(response)
    with pytest.raises(RuntimeError, match='No valid cost'):
        model.query([])


def test_initial_zero_profit_is_valid_if_bots_actually_executed():
    validate_initial_execution([{'day': 0, 'seat_pass': 0, 'bots': {
        'p0': {'pnl': 0, 'decisions': 1000, 'disabled': False, 'errors': 0}}}], 1000)


def test_initial_startup_failure_is_invalid_even_when_error_counter_is_zero():
    with pytest.raises(RuntimeError, match='refusing LLM development'):
        validate_initial_execution([{'day': 0, 'seat_pass': 0, 'bots': {
            'p0': {'pnl': 0, 'decisions': 0, 'disabled': True, 'errors': 0,
                   'error_samples': ["startup error: PermissionError: /bots/seat0/trader.py"]}}}], 1000)


def test_queue_continues_after_failure_without_resuming_failed_jobs(tmp_path):
    scheduler = object.__new__(Scheduler)
    scheduler.root = tmp_path
    scheduler.config = {'jobs': [{'run_id': r} for r in ('first', 'second', 'already_failed')]}
    stale = tmp_path / 'runs/already_failed'
    stale.mkdir(parents=True)
    (stale / 'status.json').write_text(json.dumps({'state': 'error'}))
    scheduler.ensure_initial = lambda: None
    seen = []
    def run_job(job):
        seen.append(job['run_id'])
        if job['run_id'] == 'first':
            raise RuntimeError('Infrastructure failure')
    scheduler.run_job = run_job
    scheduler.run(workers=1)
    assert seen == ['first', 'second']
    events = [json.loads(x) for x in (tmp_path / 'events.jsonl').read_text().splitlines()]
    assert events[-1]['failed_runs'] == ['first']


def reset_module():
    import importlib.util
    path = REPO_DIR / 'experiments/2026-11-28-d41-budget-grid-r2/scripts/discard_failed_runs.py'
    spec = importlib.util.spec_from_file_location('discard_failed_runs', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_reset_verified_symlink_keeps_link_and_accounting(tmp_path, monkeypatch):
    module = reset_module()
    root = tmp_path / 'grid-r2-primary'; data = tmp_path / 'data/grid-r2-primary'
    (root / 'runs').mkdir(parents=True); (data / 'runs/example').mkdir(parents=True)
    monkeypatch.setattr(module, 'DATA_ROOT', data)
    (data / '.storage-owner.json').write_text(json.dumps({'source_root': str(root), 'destination': str(data)}))
    (root / 'config.json').write_text(json.dumps({'jobs': [{'run_id': 'example'}]}))
    run = root / 'runs/example'; run.symlink_to(data / 'runs/example')
    (run / 'status.json').write_text(json.dumps({'state': 'error'}))
    phase = run / 'rounds/01/players/p0'; phase.mkdir(parents=True)
    (phase / 'requests.jsonl').write_text(json.dumps({'usage': {'cost': .12}}) + '\n')
    receipt = module.discard(root, ['example'], [], apply=True)
    assert run.is_symlink() and not (run / 'rounds').exists()
    assert json.loads((run / 'status.json').read_text())['state'] == 'pending'
    assert receipt['runs'][0]['discarded_recorded_cost_usd'] == .12
    assert receipt['old_run_directories_deleted']


def test_reset_rejects_unowned_symlink_and_completed_run(tmp_path):
    module = reset_module(); root = tmp_path / 'grid-r2-primary'
    (root / 'runs').mkdir(parents=True); other = tmp_path / 'unrelated'; other.mkdir()
    run = root / 'runs/example'; run.symlink_to(other)
    (root / 'config.json').write_text(json.dumps({'jobs': [{'run_id': 'example'}]}))
    with pytest.raises(ValueError, match='unverified'):
        module.discard(root, ['example'], [], apply=True)
    run.unlink(); run.mkdir()
    (run / 'status.json').write_text(json.dumps({'state': 'completed'}))
    with pytest.raises(ValueError, match='nonfailed'):
        module.discard(root, ['example'], [], apply=True)
    assert run.is_dir() and other.is_dir()
