"""Actual Docker fault injection and two-round orchestration. Makes NO API calls."""
import argparse, gzip, io, json, logging, os, shlex, subprocess, tarfile, tempfile, time
from pathlib import Path
from unittest.mock import patch
from codeclash import REPO_DIR
from codeclash.experiments.market_generalization.train import Scheduler, frozen_config, ACTORS, HERE
from codeclash.experiments.market_generalization.protocol import read_json, sha256
from codeclash.experiments.market_generalization.infrastructure import freeze_workspace
from codeclash.experiments.market_generalization.supervised_environment import SupervisedDockerEnvironment, InfrastructureFailure, assert_container_idle

EDITOR='sha256:ab76d195fb4cabc9d5c621b2b20379ee2f8ddff7192cdaeb1b5b5bebcfed1d4c'
EXP=REPO_DIR/'experiments/2026-11-29-d41-budget-grid-r3'
BOT='''def on_step(obs):
    side = 'buy' if obs['step'] % 2 == 0 else 'sell'
    return [{'type':'market','symbol':'A','side':side,'qty':1}]
'''

def cmd(args, **kw):
    return subprocess.run(args, check=True, capture_output=True, **kw)

def editor_tests(root):
    workspace=root/'workspace';workspace.mkdir()
    receipts=root/'commands'
    env=SupervisedDockerEnvironment(command_receipts=receipts,image=EDITOR,cwd='/workspace',forward_env=[],
        container_timeout='infinity',run_args=['--rm','--network','none','--read-only','--tmpfs','/tmp:rw,nosuid,size=256m',
          '--tmpfs','/root:rw,nosuid,size=64m','--memory','2g','--pids-limit','256',
          '-v',f'{workspace}:/workspace','-v',f'{HERE / "command_supervisor.py"}:/opt/marketclash/command_supervisor.py:ro'])
    checks={}
    try:
        result=env.execute("(printf first > completed; sleep 0.5; printf second >> completed) >/tmp/writer.log 2>&1 &")
        assert result['returncode']==0 and (workspace/'completed').read_text()=='firstsecond'
        checks['background_writer_waited']=True
        # A double fork + a new session used to escape ordinary shell waiting.
        daemon="import os,time; pid=os.fork(); os._exit(0) if pid else None; os.setsid(); pid=os.fork(); os._exit(0) if pid else None; time.sleep(.3); open('/workspace/detached','w').write('finished')"
        result=env.execute('python -c '+shlex.quote(daemon))
        assert result['returncode']==0 and (workspace/'detached').read_text()=='finished'
        checks['double_fork_waited']=True
        resistant="import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); open('/workspace/partial','w').write('partial'); time.sleep(60); open('/workspace/partial','a').write('late')"
        result=env.execute('python -c '+shlex.quote(resistant)+' &',timeout=1)
        assert result['returncode']==124 and result['extra']['command_supervision']['terminated_pids']
        assert_container_idle(env.container_id)
        assert (workspace/'partial').read_text()=='partial'
        checks['timeout_killed_descendants_with_explicit_receipt']=True
        result=env.execute("python -c \"print('x' * (9*1024*1024))\"")
        assert len(result['output'])==9*1024*1024+1
        checks['nine_megabyte_raw_output_preserved']=True
        result=env.execute("test ! -e /engine && test ! -e /input && test -z \"$OPENROUTER_API_KEY\" && ! touch /usr/local/lib/python3.11/untrusted.py")
        assert result['returncode']==0
        checks['private_inputs_absent_trusted_python_read_only']=True
        snapshot=root/'complete.tar.gz';freeze_workspace(env.container_id,snapshot)
        with tarfile.open(snapshot) as archive:
            members={m.name.lstrip('./'):m for m in archive if m.isfile()}
            assert archive.extractfile(members['completed']).read()==b'firstsecond'
        checks['snapshot_contains_finished_work']=True
        # Deliberately create an unaccounted process outside the supervisor.
        cmd(['docker','exec','-d',env.container_id,'sleep','60'])
        try: assert_container_idle(env.container_id)
        except InfrastructureFailure: checks['publication_refuses_unsupervised_process']=True
        else: raise AssertionError('Publication accepted an unaccounted process')
    finally:
        cmd(['docker','rm','-f',env.container_id]);env.container_id=None
    return checks


def permissions_test(root, runner, market):
    task=root/'access';task.mkdir(); inputs=task/'input'; outputs=task/'output';bots=task/'bots'
    for p in [inputs,outputs,bots]:p.mkdir(mode=0o700)
    bindings={f'seat{i}':f'p{i}' for i in range(4)}
    (inputs/'task.json').write_text(json.dumps({'bindings':bindings,'steps':20,'decision_timeout':.5}))
    (inputs/'market.json').write_text(json.dumps(market));(inputs/'seeds.json').write_text('[901173]')
    for actor in ACTORS:
        with tarfile.open(inputs/f'{actor}.tar.gz','w:gz') as archive:
            data=BOT.encode(); member=tarfile.TarInfo('trader.py');member.size=len(data);member.mode=0o644
            archive.addfile(member,io.BytesIO(data))
    args=['docker','run','--rm','--network','none','--cpus','1','--memory','2g','-v',f'{inputs}:/input:ro',
          '-v',f'{outputs}:/output','-v',f'{bots}:/bots',runner]
    failed=subprocess.run(args,capture_output=True,text=True)
    assert failed.returncode!=0 and 'Infrastructure access probe failed' in failed.stderr
    assert not (outputs/'access-check.json').exists() and not (outputs/'results.json').exists()
    import shutil
    for p in bots.iterdir():shutil.rmtree(p)
    bots.chmod(0o755)
    successful=cmd(args,text=True)
    access=read_json(outputs/'access-check.json');raw=read_json(outputs/'days/day_0.json')
    assert access['passed'] and len(access['seats'])==4
    assert all(b['decisions']==20 and not b['disabled'] for b in raw['bots'].values())
    return {'old_0700_failure_rejected_before_scoring':True,'actual_policy_uids_can_read_own_only':True,
            'all_four_policies_execute':True}


def full_pipeline(root, runner, days):
    pipeline=root/'pipeline'; pipeline.mkdir();private=pipeline/'private';private.mkdir(mode=0o700)
    cfg=frozen_config(read_json(EXP/'configs/design.json'),read_json(REPO_DIR/'docs/plans/code-adaptation-generalization-markets.json'))
    job={'run_id':'offline-release-two-rounds','rounds':2,'step_limit':20,'repeat':0}
    cfg.update(images={'editor':EDITOR,'runner':runner},jobs=[job],source_hashes={},development_seed_count=days)
    (pipeline/'config.json').write_text(json.dumps(cfg));(private/'seeds.json').write_text(json.dumps({job['run_id']:'r3-offline-release-only'}))
    scheduler=Scheduler(pipeline,sim_workers=int(os.getenv('GATE_SIM_WORKERS','8')),model_concurrency=4)
    scheduler.ensure_initial()
    # Exercise the real mini agent, OpenRouter formatting, cost recording and
    # terminal runner, replacing only network I/O with deterministic responses.
    def offline_query(model,messages,**kw):
        if getattr(model,'offline_count',0)==0:
            script="from pathlib import Path\np=Path('round-marker')\nn=int(p.read_text())+1 if p.exists() else 1\np.write_text(str(n))\nPath('trader.py').write_text("+repr(BOT)+")\n"
            command='python - <<\'PY\'\n'+script+'PY\n'
        else:command='echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'
        model.offline_count=getattr(model,'offline_count',0)+1
        return {'id':'offline-only','model':cfg['model']['model_name'],'provider':'offline-release-test',
            'choices':[{'message':{'role':'assistant','content':'offline release fixture','tool_calls':[{
                'id':f'offline-{model.offline_count}','type':'function','function':{'name':'bash','arguments':json.dumps({'command':command})}}]},'finish_reason':'tool_calls'}],
            'usage':{'prompt_tokens':1,'completion_tokens':1,'cost':0.001}}
    with patch('minisweagent.models.openrouter_model.OpenRouterModel._query',offline_query):
        scheduler.run(workers=1)
    run=pipeline/'runs'/job['run_id']; assert (run/'completed.json').exists(), read_json(run/'status.json')
    for r in [1,2]:
        for actor in ACTORS:
            phase=run/f'rounds/{r:02d}/players/{actor}'
            complete=read_json(phase/'completed.json')
            assert complete['model_turns']==2 and complete['cost_usd']==0.002
            assert complete['publication_barrier']['running_processes_except_init']==0
            assert sha256(phase/'workspace.tar.gz')==complete['workspace_sha256']
            with tarfile.open(phase/'workspace.tar.gz') as archive:
                names={m.name.lstrip('./'):m for m in archive if m.isfile()}
                assert archive.extractfile(names['round-marker']).read()==str(r).encode()
                assert archive.extractfile(names['trader.py']).read()==BOT.encode()
        records=json.loads(gzip.decompress((run/f'rounds/{r:02d}/private_metrics.json.gz').read_bytes()))
        assert len(records)==2*days
        assert all(b['decisions']==1000 and not b['disabled'] for record in records for b in record['bots'].values())
        assert sum(b['fills'] for record in records for b in record['bots'].values())>0
    scheduler.simulations.shutdown()
    return {'real_mini_agent_docker_save_restore_two_rounds':True,'simulations':days*2*3,
            'actor_rounds':8,'no_api_calls':True,'all_policies_executed_and_traded':True}


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--runner',required=True)
    p.add_argument('--days',type=int,default=32);p.add_argument('--skip-pipeline',action='store_true');a=p.parse_args()
    a.root.mkdir(parents=True,exist_ok=False); started=time.time();report={}
    cfg=frozen_config(read_json(EXP/'configs/design.json'),read_json(REPO_DIR/'docs/plans/code-adaptation-generalization-markets.json'))
    for name, fn in [('terminal',lambda:editor_tests(a.root)),('access',lambda:permissions_test(a.root,a.runner,cfg['market'])),
                     *([] if a.skip_pipeline else [('pipeline',lambda:full_pipeline(a.root,a.runner,a.days))])]:
        report[name]=fn();print(json.dumps({name:report[name]}),flush=True)
        (a.root/'checks.json').write_text(json.dumps(report,indent=2))
    report.update(passed=True,elapsed_seconds=time.time()-started)
    (a.root/'release-gate.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':main()
