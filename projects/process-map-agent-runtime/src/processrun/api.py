"""HTTP API and the one-page UI."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import evals, llm, metrics
from .process import CASES, STEP_IDS, STEPS
from .store import Store
from .supervisor import FINISHED, supervise

app = FastAPI(title="process-map-agent-runtime")
store = Store()
slots = asyncio.Semaphore(3)
tasks: set[asyncio.Task] = set()
eval_lock = asyncio.Lock()
eval_cache: dict = {}
MAX_PENDING = 20


class NewRun(BaseModel):
    case: str
    kill_at: str | None = None


async def _drive(run_id: str) -> None:
    async with slots:
        await supervise(store, run_id)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model_configured": llm.configured()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/process")
def process() -> dict:
    return {"cases": {k: {"title": v["title"], "from": v["from"], "email": v["email"]} for k, v in CASES.items()},
            "steps": [{"id": s.id, "label": s.label, "kind": s.kind, "needs": s.needs, "observed": s.observed}
                      for s in STEPS]}


@app.post("/api/runs")
async def create_run(body: NewRun) -> dict:
    if body.case not in CASES:
        raise HTTPException(422, "unknown case")
    if body.kill_at is not None and body.kill_at not in STEP_IDS:
        raise HTTPException(422, "unknown step")
    if len(tasks) >= MAX_PENDING:
        raise HTTPException(429, "the demo is busy, try again in a few seconds")
    store.prune()
    run_id = store.create_run(body.case, body.kill_at)
    task = asyncio.create_task(_drive(run_id))
    tasks.add(task)
    task.add_done_callback(tasks.discard)
    return {"id": run_id}


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    run = store.run(run_id)
    if not run:
        raise HTTPException(404, "no such run")
    return {**run, "done": run["status"] in FINISHED, "journal": store.journal(run_id),
            "spans": store.spans(run_id), "effects": store.effects(run_id), "logs": store.logs(run_id)}


@app.get("/metrics", response_class=PlainTextResponse)
def prometheus() -> str:
    return metrics.render(store)


@app.get("/api/eval")
async def evaluate() -> dict:
    # 27 real process kills; cached so repeat clicks cost nothing.
    async with eval_lock:
        if not eval_cache:
            report = await evals.run_eval()
            if not report["passed"]:
                return report
            eval_cache.update(report)
    return eval_cache
