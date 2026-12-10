import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from tidd import __version__, council, evaluation, gateway, planner

STATIC = Path(__file__).parent / "static"
LOGS: dict[str, list[dict]] = {}
JOBS: dict[str, dict] = {}
KEEP = 200

app = FastAPI(title="tenant-inference-decision-desk", version=__version__)


class PlanIn(BaseModel):
    spikes: dict[str, float] = Field(default_factory=dict)
    limits_on: bool = True


class DecisionIn(BaseModel):
    session: str = Field(min_length=6, max_length=40)
    decision: str
    decider: str = Field(default="", max_length=80)
    reason: str = Field(default="", max_length=300)


def _keep(store: dict, key: str, value) -> None:
    store[key] = value
    while len(store) > KEEP:
        store.pop(next(iter(store)), None)


def _review(pid: str) -> dict:
    if pid not in council.BY_ID:
        raise HTTPException(404, "unknown proposal")
    return council.review(pid)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "tenants": len(planner.TENANTS)}


@app.post("/api/plan")
def make_plan(body: PlanIn) -> dict:
    if any(not 0 < v <= 20 for v in body.spikes.values()):
        raise HTTPException(422, "a spike multiplier must be between 0 and 20")
    return planner.plan(body.spikes, limits_on=body.limits_on) | {"baseline": planner.baseline_total()}


@app.get("/api/options")
def options() -> list[dict]:
    return [o | {"cost_per_1k": round(planner.pooled_cost_per_1k(o), 4)} for o in planner.OPTIONS]


@app.get("/api/proposals")
def proposals() -> list[dict]:
    return [{k: p[k] for k in ("id", "title", "text")} for p in council.PROPOSALS]


@app.get("/api/proposals/{pid}/review")
def review(pid: str) -> dict:
    return _review(pid)


@app.post("/api/proposals/{pid}/decision")
def decide(pid: str, body: DecisionIn) -> list[dict]:
    r = _review(pid)
    log = LOGS.get(body.session, [])
    try:
        entry = council.record(r, body.decision, body.decider, body.reason, len(log) + 1)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    _keep(LOGS, body.session, [*log, entry])
    return LOGS[body.session]


def _narrate(job: str, r: dict, visitor: str) -> None:
    try:
        g = gateway.chat(*council.narrate_prompt(r), visitor=visitor, max_tokens=90)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}."}
        return
    out = {"state": "done", "tier": g["tier"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        JOBS[job] = out | {"used": False, "note": "The gateway had no language model available. The computed checks stand."}
        return
    ok, why = council.check_narrative(g["text"], r)
    JOBS[job] = out | {"used": ok, "check": why, "text": g["text"].strip()}


@app.post("/api/proposals/{pid}/narrative")
def narrative(pid: str, request: Request) -> dict:
    r = _review(pid)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:64]
    job = uuid.uuid4().hex[:12]
    _keep(JOBS, job, {"state": "pending"})
    threading.Thread(target=_narrate, args=(job, r, visitor), daemon=True).start()
    return {"job": job}


@app.get("/api/jobs/{job}")
def job_state(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluation.evaluate()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
