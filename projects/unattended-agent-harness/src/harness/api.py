"""HTTP surface. Visitors pick sample tasks; no visitor-supplied code is ever executed."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import llm, pipeline
from .tasks import BY_ID, TASKS

app = FastAPI(title="unattended-agent-harness")
STATIC = Path(__file__).parent / "static"
DECISIONS: Counter[str] = Counter()
SLOTS = BoundedSemaphore(4)


class RunRequest(BaseModel):
    task: str
    use_model: bool = False
    eval_loop: bool = True
    behaviour_checks: bool = True
    guardrails: bool = True


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "model_gateway": llm.enabled()}


@app.get("/api/tasks")
def tasks() -> list[dict]:
    return [{"id": t.id, "title": t.title, "ask": t.ask, "area": t.area} for t in TASKS]


@app.post("/api/run")
def run(req: RunRequest, request: Request) -> dict:
    if req.task not in BY_ID:
        raise HTTPException(404, "unknown task")
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    if not SLOTS.acquire(timeout=30):
        raise HTTPException(429, "busy, try again")
    try:
        config = pipeline.Config(req.eval_loop, req.behaviour_checks, req.guardrails)
        result = pipeline.run(BY_ID[req.task], config, req.use_model, visitor)
    finally:
        SLOTS.release()
    DECISIONS[result["decision"]] += 1
    return result


@app.get("/api/queue")
def queue(eval_loop: bool = True, behaviour_checks: bool = True, guardrails: bool = True) -> dict:
    return pipeline.queue(pipeline.Config(eval_loop, behaviour_checks, guardrails))


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> str:
    lines = ["# HELP harness_decisions_total Agent changes by outcome since start.", "# TYPE harness_decisions_total counter"]
    lines += [f'harness_decisions_total{{decision="{d}"}} {DECISIONS[d]}' for d in ("merged", "person", "rejected")]
    return "\n".join(lines) + "\n"
