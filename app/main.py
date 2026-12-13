from dataclasses import asdict
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from app.engine import Task, WorkflowError, execute
from app.agents import AGENTS


class TaskInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(pattern=r'^[a-zA-Z0-9_-]{1,40}$')
    agent: str = Field(min_length=1, max_length=40)
    text: str = Field(max_length=4000)
    depends_on: list[str] = Field(default_factory=list, max_length=30)
    retries: int = Field(default=0, ge=0, le=2)


class WorkflowInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    tasks: list[TaskInput] = Field(min_length=1, max_length=30)


app = FastAPI(title='Multi-Agent Orchestrator — offline prototype')


@app.get('/health')
def health():
    return {'status': 'ok', 'mode': 'offline'}


@app.get('/agents')
def agents():
    return {'agents': sorted(AGENTS)}


@app.post('/workflows/run')
def run(body: WorkflowInput):
    tasks = [Task(t.id, t.agent, t.text, tuple(t.depends_on), t.retries) for t in body.tasks]
    try:
        results = execute(tasks, AGENTS)
    except WorkflowError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {'status': 'succeeded' if all(r.status == 'succeeded' for r in results.values()) else 'partial_failure',
            'execution_order': list(results), 'results': {k: asdict(v) for k, v in results.items()}}
