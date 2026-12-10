"""FastAPI service: run a task, read its trail, search context as the task would."""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from task_sandbox import __version__, knowledge, world
from task_sandbox.runs import Harness

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="agent-task-identity-sandbox", version=__version__)
harness = Harness()


class RunRequest(BaseModel):
    agent: str
    verify: bool = True


def _known(run_id: str) -> dict:
    run = harness.runs.get(run_id)
    if not run:
        raise HTTPException(404, "no such run")
    return run


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "runs": len(harness.runs)}


@app.get("/api/world")
def get_world() -> dict:
    return {"task": world.TASK, "agents": [{"id": a.id, "title": a.title, "blurb": a.blurb} for a in world.AGENTS],
            "resources": [{"id": r.id, "source": r.source, "title": r.title, "granted": r.id in world.GRANT_READ}
                          for r in world.RESOURCES],
            "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/runs")
def create_run(req: RunRequest, request: Request) -> dict:
    if req.agent not in world.AGENT_BY_ID:
        raise HTTPException(422, "unknown agent")
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    run = harness.run(req.agent, req.verify, visitor)
    return {**run, "trail": harness.trail(run["id"])}


@app.post("/api/runs/{run_id}/reuse")
def reuse(run_id: str) -> dict:
    _known(run_id)
    return {**harness.reuse(run_id), "trail": harness.trail(run_id)}


@app.get("/api/search")
def search(q: str = Query(min_length=1, max_length=120)) -> dict:
    return knowledge.search(q)


@app.get("/api/audit")
def audit() -> dict:
    return harness.audit.verify()


@app.post("/api/audit/tamper-check")
def tamper() -> dict:
    return harness.audit.tamper_check()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
