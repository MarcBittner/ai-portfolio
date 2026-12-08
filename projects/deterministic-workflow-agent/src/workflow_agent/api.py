import asyncio
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from . import data, evals, llm
from .chooser import LLMChooser, PolicyChooser
from .engine import PAUSED, TERMINAL, Conflict, Engine
from .steps import STEPS
from .store import Store

app = FastAPI(title="deterministic-workflow-agent")
store = Store(os.environ.get("DWA_DB", ":memory:"))
engine = Engine(store)
pool = ThreadPoolExecutor(max_workers=4)
STATIC = Path(__file__).parent / "static"
_choosers: dict[str, str] = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _chooser(rid: str, visitor: str = ""):
    return LLMChooser(visitor) if _choosers.get(rid) == "llm" else PolicyChooser()


class RunIn(BaseModel):
    scenario: str
    chooser: str = "llm"


class DecideIn(BaseModel):
    decision: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/scenarios")
def scenarios():
    return {
        "scenarios": [
            {"id": k, **{f: v[f] for f in ("title", "blurb", "order")}}
            for k, v in data.SCENARIOS.items()
        ],
        "steps": [
            {"name": s.name, "effect": s.effect, "risky": s.risky, "summary": s.summary}
            for s in STEPS
        ],
        "gateway": bool(llm.gateway_url()),
        "guardrails": evals.GUARDRAILS,
    }


@app.post("/api/runs")
def create_run(body: RunIn, request: Request):
    if body.scenario not in data.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    rid = engine.start(body.scenario)
    _choosers[rid] = body.chooser if body.chooser in ("llm", "policy") else "policy"
    if len(_choosers) > 500:
        _choosers.pop(next(iter(_choosers)))
    pool.submit(engine.advance, rid, _chooser(rid, _visitor(request)))
    return {"id": rid}


def _view(run: dict, events: list[dict]) -> dict:
    return {
        "id": run["id"],
        "scenario": run["scenario"],
        "status": run["status"],
        "reason": run["reason"],
        "done": run["state"]["done"],
        "approval": run["state"]["approval"],
        "events": events,
        "effects": store.effects(run["id"]),
        "attempts": store.attempts(run["id"]),
    }


@app.get("/api/runs/{rid}")
def get_run(rid: str):
    run = store.run(rid)
    if not run:
        raise HTTPException(404, "unknown run")
    return _view(run, store.events(rid))


@app.get("/api/runs/{rid}/stream")
async def stream(rid: str, after: int = 0):
    if not store.run(rid):
        raise HTTPException(404, "unknown run")

    async def gen():
        last, idle = after, 0
        while idle < 600:
            evs = store.events(rid, last)
            for e in evs:
                last = e["id"]
                yield f"id: {last}\ndata: {json.dumps(e)}\n\n"
            status = store.run(rid)["status"]
            if status in PAUSED + TERMINAL and not evs:
                yield f"event: end\ndata: {json.dumps({'status': status})}\n\n"
                return
            idle = 0 if evs else idle + 1
            await asyncio.sleep(0.25)

    return StreamingResponse(
        gen(), media_type="text/event-stream", headers={"cache-control": "no-cache"}
    )


@app.post("/api/runs/{rid}/decide")
def decide(rid: str, body: DecideIn, request: Request):
    if body.decision not in ("approve", "reject"):
        raise HTTPException(422, "decision must be approve or reject")
    try:
        run = engine.decide(rid, body.decision)
    except KeyError:
        raise HTTPException(404, "unknown run") from None
    except Conflict as e:
        raise HTTPException(409, str(e)) from None
    if run["status"] == "running":
        pool.submit(engine.advance, rid, _chooser(rid, _visitor(request)))
    return {"status": run["status"]}


@app.post("/api/runs/{rid}/resume")
def resume(rid: str, request: Request):
    try:
        engine.resume(rid)
    except KeyError:
        raise HTTPException(404, "unknown run") from None
    except Conflict as e:
        raise HTTPException(409, str(e)) from None
    pool.submit(engine.advance, rid, _chooser(rid, _visitor(request)))
    return {"status": "running"}


@app.get("/api/eval")
def run_eval(disable: str | None = None):
    if disable and disable not in evals.GUARDRAILS:
        raise HTTPException(422, "unknown guardrail")
    return evals.run_suite(disable or None)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
