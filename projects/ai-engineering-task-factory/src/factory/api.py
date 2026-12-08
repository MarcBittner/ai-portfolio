from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from factory import __version__, llm
from factory.engine import AlreadyDecided, Engine, NotFound
from factory.evaluate import run_eval
from factory.tasks import TASKS
from factory.tools import TOOLS

app = FastAPI(title="ai-engineering-task-factory", version=__version__)
engine = Engine()
STATIC = Path(__file__).parent / "static"
_eval_cache: dict[str, dict] = {}


class RunRequest(BaseModel):
    policy: str = "strict"
    use_llm: bool = True
    crash_after: int | None = Field(default=None, ge=1, le=20)
    tasks: list[str] | None = None


class Decision(BaseModel):
    call_id: int
    approve: bool


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.configured()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/catalogue")
def catalogue() -> dict:
    return {"tasks": [{"id": t["id"], "title": t["title"], "ticket": t["ticket"],
                       "area": t["area"], "risk": t["risk"]} for t in TASKS],
            "tools": [{"name": t.name, "description": t.description, "risky": t.risky,
                       "schema": t.schema} for t in TOOLS.values()],
            "gateway": llm.configured()}


@app.post("/api/runs")
def create_run(req: RunRequest, request: Request) -> dict:
    if sum(1 for r in engine.runs.values() if r.active) >= 3:
        raise HTTPException(429, "three factory runs are already going; wait a moment")
    try:
        run = engine.start(req.policy, req.use_llm, req.crash_after, _visitor(request), req.tasks)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"id": run.id}


def _run(run_id: str) -> dict:
    try:
        return engine.snapshot(run_id)
    except NotFound as exc:
        raise HTTPException(404, "no such run") from exc


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    return _run(run_id)


@app.get("/api/runs/{run_id}/trace")
def get_trace(run_id: str, task: str | None = None) -> dict:
    _run(run_id)
    return {"calls": engine.trace(run_id, task)}


@app.post("/api/runs/{run_id}/decide")
def decide(run_id: str, d: Decision) -> dict:
    try:
        engine.decide(run_id, d.call_id, d.approve)
    except NotFound as exc:
        raise HTTPException(404, "no such run or call") from exc
    except AlreadyDecided as exc:
        raise HTTPException(409, str(exc)) from exc
    return _run(run_id)


@app.post("/api/runs/{run_id}/resume")
def resume(run_id: str) -> dict:
    try:
        engine.resume(run_id)
    except NotFound as exc:
        raise HTTPException(404, "no such run") from exc
    except AlreadyDecided as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"id": run_id}


@app.get("/api/runs/{run_id}/events")
async def events(run_id: str) -> StreamingResponse:
    _run(run_id)

    async def gen():
        last = -1
        for _ in range(1500):
            snap = engine.snapshot(run_id)
            if snap["version"] != last:
                last = snap["version"]
                yield f"data: {json.dumps(snap)}\n\n"
            elif snap["status"] in ("done", "crashed", "awaiting_approval"):
                return
            await asyncio.sleep(0.3)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"cache-control": "no-cache", "x-accel-buffering": "no"})


@app.get("/api/eval")
async def evaluation(policy: str = "strict") -> dict:
    if policy not in ("strict", "lax"):
        raise HTTPException(422, "policy must be strict or lax")
    if policy not in _eval_cache:
        _eval_cache[policy] = await asyncio.to_thread(run_eval, policy)
    return _eval_cache[policy]


