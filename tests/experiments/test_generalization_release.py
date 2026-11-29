"""Release gates for observation budgets, complete scoring and queue containment."""
import copy
import json
import logging
from pathlib import Path

import pytest
from minisweagent.environments.local import LocalEnvironment
from minisweagent.models import get_model

from codeclash import REPO_DIR
from codeclash.agents.minisweagent import ClashAgent
from codeclash.experiments.market_generalization.protocol import day_schedule
from codeclash.experiments.market_generalization.train import (
    ACTORS, Scheduler, frozen_config, validate_competition,
)


def config():
    return frozen_config(
        json.loads((REPO_DIR / 'experiments/2026-11-28-d41-budget-grid-r2/configs/design.json').read_text()),
        json.loads((REPO_DIR / 'docs/plans/code-adaptation-generalization-markets.json').read_text()),
    )


@pytest.mark.parametrize('size', [9999, 10000, 20000, 9 * 1024 * 1024])
def test_actual_model_message_is_clipped_but_raw_output_is_retained(size):
    cfg = config()
    model = get_model(config=cfg['model'])
    agent = ClashAgent(model, LocalEnvironment(), logger=logging.getLogger('release-test'), **cfg['agent'])
    message = {'extra': {'actions': [{'command': 'synthetic', 'tool_call_id': 'offline'}]}}
    raw = {'output': '界' * size, 'returncode': 0, 'exception_info': ''}
    observation = model.format_observation_messages(message, [raw], agent.get_template_vars())[0]
    prepared = model._prepare_messages_for_api([observation])[0]
    assert prepared['content'].count('界') == min(size, 10000)
    assert len(prepared['content'].encode()) < 35000
    assert observation['extra']['raw_output'] == raw['output']
    assert 'extra' not in prepared


def records():
    schedule = day_schedule('release-test-only', 0, 32, 4)
    return schedule, [dict(a, bots={p: {'disabled': False} for p in ACTORS},
                           scores={p: 0.0 for p in ACTORS}) for a in schedule]


@pytest.mark.parametrize('fault', ['missing', 'duplicate', 'identity', 'nan', 'missing_actor'])
def test_incomplete_or_misbound_competition_never_becomes_feedback(fault):
    schedule, samples = records()
    samples = copy.deepcopy(samples)
    if fault == 'missing': samples.pop()
    if fault == 'duplicate': samples.append(samples[0])
    if fault == 'identity': samples[0]['bindings']['seat0'] = 'p9'
    if fault == 'nan': samples[0]['scores']['p0'] = float('nan')
    if fault == 'missing_actor': del samples[0]['bots']['p0']
    with pytest.raises(RuntimeError): validate_competition(samples, schedule, 1000)


def test_generated_program_failure_is_not_filtered_as_infrastructure_failure():
    schedule, samples = records()
    samples[0]['bots']['p0'] = {'disabled': True, 'decisions': 0, 'error_samples': ['SyntaxError in submitted policy']}
    validate_competition(samples, schedule, 1000)


def test_new_queue_stops_admitting_jobs_after_first_unhandled_failure(tmp_path):
    scheduler = object.__new__(Scheduler)
    scheduler.root = tmp_path
    scheduler.config = {'execution_controls': {'stop_queue_on_failure': True},
                        'jobs': [{'run_id': 'first'}, {'run_id': 'must_not_start'}]}
    scheduler.ensure_initial = lambda: None
    seen = []
    def run(job):
        seen.append(job['run_id'])
        raise RuntimeError('Injected access failure')
    scheduler.run_job = run
    scheduler.run(workers=1)
    assert seen == ['first']
    assert json.loads((tmp_path / 'queue-halted.json').read_text())['run_id'] == 'first'


def test_frozen_source_change_prevents_scheduler_start(tmp_path):
    (tmp_path / 'config.json').write_text(json.dumps({
        'infrastructure_version': 3, 'source_hashes': {'codeclash/experiments/market_generalization/train.py': 'wrong'},
    }))
    with pytest.raises(RuntimeError, match='Frozen source changed'):
        Scheduler(tmp_path)


def test_authorized_r3_grid_and_node_partition_are_exactly_200():
    from collections import Counter
    from codeclash.experiments.market_generalization.protocol import jobs
    root = REPO_DIR / 'experiments/2026-11-29-d41-budget-grid-r3/configs'
    grid = jobs(json.loads((root / 'design.json').read_text()))
    assert Counter((j['rounds'], j['step_limit']) for j in grid) == {
        (r, t): 8 for r in (5, 10, 15, 20, 25) for t in (20, 25, 30, 35, 40)
    }
    cluster = json.loads((root / 'cluster.json').read_text())
    ids = sum(cluster['assignment'].values(), [])
    assert len(ids) == len(set(ids)) == 200
    assert set(ids) == {j['run_id'] for j in grid}
    assert sum(j['rounds'] for j in grid) == 3000
