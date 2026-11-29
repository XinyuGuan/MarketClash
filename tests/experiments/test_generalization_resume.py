import copy
from minisweagent.agents.default import DefaultAgent
from codeclash.experiments.market_generalization.train import restore_interrupted_agent

class Model:
    def __init__(self):self.seen=[]
    def get_template_vars(self):return {}
    def format_message(self, **kw):return kw
    def serialize(self):return {}
    def query(self,messages):
        self.seen.append(copy.deepcopy(messages))
        return {'role':'assistant','content':'next','extra':{'cost':.03,'actions':[]}}
    def format_observation_messages(self,*args):return [{'role':'tool','content':'ok'}]

class Environment:
    def get_template_vars(self):return {}
    def serialize(self):return {}


def history():
    return {'info':{'exit_status':'OpenRouterAPIError','model_stats':{'api_calls':20}},
            'messages':[{'role':'system','content':'original rules'},
                        {'role':'user','content':'original task'},
                        {'role':'assistant','content':'prior action'},
                        {'role':'tool','content':'prior observation'},
                        {'role':'exit','content':'network timeout'}]}


def test_resume_at_native_cap_does_not_make_another_query():
    model=Model(); agent=DefaultAgent(model,Environment(),system_template='new rules',instance_template='new task',step_limit=20,cost_limit=1)
    saved=history();restore_interrupted_agent(agent,saved,.20)
    result=agent.run()
    assert result['exit_status']=='LimitsExceeded'
    assert not model.seen
    assert agent.n_calls==20 and agent.cost==.20
    assert agent.messages[:-1]==saved['messages'][:-1]
    assert saved['messages'][-1]['content']=='network timeout'


def test_resume_keeps_history_cost_and_only_remaining_turns():
    model=Model(); agent=DefaultAgent(model,Environment(),system_template='new rules',instance_template='new task',step_limit=21,cost_limit=1)
    saved=history();restore_interrupted_agent(agent,saved,.98)
    result=agent.run()
    assert result['exit_status']=='LimitsExceeded'
    assert len(model.seen)==1 and model.seen[0]==saved['messages'][:-1]
    assert agent.n_calls==21 and agent.cost==1.01
