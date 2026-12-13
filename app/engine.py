"""Deterministic, in-memory DAG execution with allowlisted agent functions."""
from collections import deque
from dataclasses import dataclass
from time import perf_counter
from typing import Callable, Literal


class WorkflowError(ValueError):
    pass


class TransientAgentError(Exception):
    """Only raise for safe-to-retry, side-effect-free work."""


@dataclass(frozen=True)
class Task:
    id: str
    agent: str
    text: str
    depends_on: tuple[str, ...] = ()
    retries: int = 0


@dataclass(frozen=True)
class Result:
    status: Literal['succeeded', 'failed', 'blocked']
    output: str | None
    attempts: int
    elapsed_ms: float
    error: str | None = None


Agent = Callable[[str, dict[str, str]], str]


def plan(tasks: list[Task], agents: dict[str, Agent]) -> list[str]:
    """Validate the entire workflow before any task is executed."""
    if not 1 <= len(tasks) <= 30:
        raise WorkflowError('Provide 1–30 tasks')
    by_id = {t.id: t for t in tasks}
    if len(by_id) != len(tasks):
        raise WorkflowError('Duplicate task ID')
    children: dict[str, list[str]] = {t.id: [] for t in tasks}
    incoming = {}
    for task in tasks:
        if task.agent not in agents:
            raise WorkflowError(f'Unknown agent: {task.agent}')
        if not 0 <= task.retries <= 2:
            raise WorkflowError('Retries must be 0–2')
        if len(set(task.depends_on)) != len(task.depends_on):
            raise WorkflowError(f'Duplicate dependency: {task.id}')
        incoming[task.id] = len(task.depends_on)
        for dep in task.depends_on:
            if dep not in by_id:
                raise WorkflowError(f'Unknown dependency: {dep}')
            children[dep].append(task.id)
    ready = deque(t.id for t in tasks if incoming[t.id] == 0)
    order = []
    while ready:
        node = ready.popleft()
        order.append(node)
        for child in children[node]:
            incoming[child] -= 1
            if incoming[child] == 0:
                ready.append(child)
    if len(order) != len(tasks):
        raise WorkflowError('Dependency graph contains a cycle')
    return order


def execute(tasks: list[Task], agents: dict[str, Agent]) -> dict[str, Result]:
    order = plan(tasks, agents)
    by_id = {t.id: t for t in tasks}
    results: dict[str, Result] = {}
    for node in order:
        task = by_id[node]
        failed = [d for d in task.depends_on if results[d].status != 'succeeded']
        if failed:
            results[node] = Result('blocked', None, 0, 0, 'Dependency failed or blocked: ' + ', '.join(failed))
            continue
        context = {d: results[d].output or '' for d in task.depends_on}
        start = perf_counter()
        for attempt in range(1, task.retries + 2):
            error = None
            try:
                output = agents[task.agent](task.text, dict(context))
                if not isinstance(output, str) or len(output) > 20000:
                    raise ValueError('Invalid agent output')
                results[node] = Result('succeeded', output, attempt, round((perf_counter()-start)*1000, 3))
                break
            except TransientAgentError:
                if attempt <= task.retries:
                    continue
                error = 'Retry limit reached'
            except Exception:
                # Do not return internal exception text or secrets to API clients.
                error = 'Agent execution failed'
            results[node] = Result('failed', None, attempt, round((perf_counter()-start)*1000, 3), error)
            break
    return results
