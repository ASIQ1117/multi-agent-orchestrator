import pytest
from app.engine import Task, execute, WorkflowError, TransientAgentError
from app.agents import AGENTS
from fastapi.testclient import TestClient
from app.main import app


def test_dag_context():
    results = execute([Task('report','compose','Report',('keywords','excerpt')), Task('keywords','extract','audio audio text'), Task('excerpt','summarize','hello world')], AGENTS)
    assert list(results) == ['keywords','excerpt','report']
    assert 'keywords: audio, text' in results['report'].output
    assert 'excerpt: hello world' in results['report'].output


@pytest.mark.parametrize('tasks', [
    [Task('a','extract','x',('b',)),Task('b','extract','x',('a',))],
    [Task('a','extract','x',('missing',))],
    [Task('a','extract','x'),Task('a','extract','y')],
    [Task('a','unknown','x')],
    [Task('a','extract','x'),Task('b','compose','x',('a','a'))],
    [Task('a','extract','x',('a',))],
])
def test_invalid_graph(tasks):
    with pytest.raises(WorkflowError):
        execute(tasks, AGENTS)


def test_validate_before_execution():
    calls = []
    def record(text, ctx):
        calls.append(text)
        return text
    with pytest.raises(WorkflowError):
        execute([Task('a','record','x'),Task('b','record','x',('b',))], {'record':record})
    assert not calls


def test_transient_retry():
    attempts = []
    def flaky(text, ctx):
        attempts.append(1)
        if len(attempts) == 1:
            raise TransientAgentError()
        return 'ok'
    r = execute([Task('a','flaky','x',retries=1)], {'flaky':flaky})['a']
    assert (r.status, r.attempts, r.output) == ('succeeded',2,'ok')


def test_retry_exhaustion():
    def flaky(text, ctx):
        raise TransientAgentError()
    r = execute([Task('a','flaky','x',retries=2)], {'flaky':flaky})['a']
    assert (r.status,r.attempts) == ('failed',3)


def test_failure_blocks_descendants_not_independent_tasks():
    def broken(text,ctx):
        raise RuntimeError('private details')
    r = execute([Task('a','broken','x',retries=2),Task('b','compose','x',('a',)),Task('c','compose','x',('b',)),Task('d','extract','works')], {**AGENTS,'broken':broken})
    assert r['a'].attempts == 1
    assert r['a'].error == 'Agent execution failed'
    assert r['b'].status == r['c'].status == 'blocked'
    assert r['d'].status == 'succeeded'


def test_context_isolation():
    def mutate(text,ctx):
        ctx['a'] = 'changed'
        return 'done'
    r = execute([Task('a','summarize','original'),Task('b','mutate','',('a',)),Task('c','compose','',('a',))],{**AGENTS,'mutate':mutate})
    assert r['c'].output == 'a: original'


def test_api():
    c = TestClient(app)
    assert c.get('/health').json()['mode'] == 'offline'
    assert len(c.get('/agents').json()['agents']) == 3
    r = c.post('/workflows/run',json={'tasks':[{'id':'a','agent':'extract','text':'audio audio'}]})
    assert r.status_code == 200 and r.json()['results']['a']['output'] == 'audio'
    assert c.post('/workflows/run',json={'tasks':[{'id':'a','agent':'bad','text':'x'}]}).status_code == 422
    assert c.post('/workflows/run',json={'tasks':[{'id':'a','agent':'extract','text':'x','retries':3}]}).status_code == 422
