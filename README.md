# Multi-Agent Orchestrator

An AI-assisted learning prototype for coordinating tasks across specialized agents. The demonstration agents are deterministic Python functions, **not live LLMs**. No credentials, network access, or external model calls are required.

## Architecture

```mermaid
flowchart LR
    A[Workflow JSON] --> B[Validate agent allowlist and DAG]
    B --> C[Topological scheduler]
    C --> D[Keyword extraction]
    C --> E[Text excerpt]
    D --> F[Compose report]
    E --> F
    F --> G[Result and execution trace]
```

The scheduler validates all dependencies before executing any work. Each task receives its direct dependencies' outputs, not a global mutable memory. Failed tasks block their descendants; unrelated tasks still execute. Retries are limited to explicitly classified transient errors from safe-to-retry agents. Execution is sequential, not parallel.

## Local setup

Python 3.11 recommended. Create and activate a virtual environment, then run:

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` and submit `examples/workflow.json` to `POST /workflows/run`. Or use curl (on Windows PowerShell, use `curl.exe`):

```sh
curl -X POST http://127.0.0.1:8000/workflows/run -H "Content-Type: application/json" --data-binary @examples/workflow.json
```

The response includes the execution order, each task's output, status, attempt count, elapsed time and safe error message. Invalid DAGs return HTTP 422; valid workflows with failed tasks return HTTP 200 with `partial_failure` in the response body.

## Validation

13 local pytest cases passed in the development environment (Python with FastAPI 0.128.2). Coverage includes ordering and context passing, cycle detection, missing and duplicate dependencies, unknown agents, duplicate IDs, validation before execution, bounded retries, failure propagation, context isolation and API validation. These are functional tests, not LLM quality evaluations. Docker and GitHub Actions are provided but not yet run remotely. Dependency ranges are not a lockfile.

## Production roadmap

- Introduce real LLM adapters with timeouts, cost limits and structured output validation.
- Add asynchronous workers, persistent job state, cancellation and idempotency.
- Add authorized tool calls with explicit approval for side effects; never retry ambiguous external writes blindly.
- Add trace IDs, authentication, request size limits, rate limiting and tenant isolation.
- Benchmark task success, latency, quality and inference cost against a single-agent baseline.

This is a local demonstration, not a production service. Do not expose it to untrusted users or process confidential inputs. No proprietary source code is included. Review, run and extend the AI-assisted implementation before describing it in interviews.
