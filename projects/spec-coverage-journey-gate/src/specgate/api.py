"""HTTP surface. Visitors pick samples; no visitor-supplied code is ever executed."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import agent, evaluate, gate, llm
from .tasks import BY_ID, TASKS, Task

app = FastAPI(title="spec-coverage-journey-gate")
STATIC = Path(__file__).parent / "static"


class RunRequest(BaseModel):
    task: str
    use_model: bool = True


class BadRequest(BaseModel):
    task: str
    kind: str


def _task(task_id: str) -> Task:
    if task_id not in BY_ID:
        raise HTTPException(404, "unknown task")
    return BY_ID[task_id]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "model_gateway": llm.enabled()}


@app.get("/api/tasks")
def tasks() -> dict:
    return {"rules": agent.RULES, "tasks": [{"id": t.id, "title": t.title, "spec": t.spec, "source": t.source,
                                             "existing_tests": t.existing_tests, "bad": list(t.bad)} for t in TASKS]}


@app.post("/api/run")
def run(req: RunRequest, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    return agent.run(_task(req.task), req.use_model, visitor)


@app.post("/api/bad")
def bad(req: BadRequest) -> dict:
    task = _task(req.task)
    if req.kind not in task.bad:
        raise HTTPException(404, "unknown attempt")
    _, tests, code = task.bad[req.kind]
    return {"source": "planted bad change", "tests": tests, "code": code, **gate.judge(task, tests, code)}


@lru_cache(maxsize=1)
def _baseline() -> list[dict]:
    return gate.baseline()


@lru_cache(maxsize=1)
def _scorecard() -> dict:
    return evaluate.scorecard()


@app.get("/api/baseline")
def baseline() -> list[dict]:
    return _baseline()


@app.get("/api/evaluation")
def evaluation() -> dict:
    return _scorecard()
