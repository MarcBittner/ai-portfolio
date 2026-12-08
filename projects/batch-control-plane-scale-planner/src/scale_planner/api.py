from __future__ import annotations

import time
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import artifacts, memo, model, reader
from .evaluate import run as run_eval

app = FastAPI(title="batch-control-plane-scale-planner", version="0.1.0")
STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 300
_audit: OrderedDict[str, list[dict]] = OrderedDict()

SAMPLES = {
    "quick fix": "Peak batches are backing up. Move the dispatch queue to Redis, add more worker pods, and write job history straight to ClickHouse. We will skip idempotency for now.",
    "safe but too small": "First add idempotency keys and an outbox. Then move dispatch to Redis, send history to ClickHouse, put RDS Proxy in front of the database and autoscale workers.",
    "full plan": "Add an outbox and move history to ClickHouse. Pick a shard key, backfill it and adopt Vitess with 8 shards. Put RDS Proxy in front, autoscale workers, partition the scheduler into 16 partitions and give customers a separate sandbox.",
}

best_plan = lru_cache(maxsize=32)(model.best_plan)


class PlanReq(BaseModel):
    growth: float = Field(default=10, ge=1, le=12)
    engineers: int = Field(default=5, ge=2, le=12)
    levers: list[str] | None = Field(default=None, max_length=20)
    shards: int = Field(default=8, ge=1, le=16)
    schedulers: int = Field(default=8, ge=1, le=16)
    session: str = Field(default="anon", max_length=64)
    use_llm: bool = False


class ReadReq(BaseModel):
    text: str = Field(min_length=3, max_length=800)
    use_llm: bool = False


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _plan(r: PlanReq) -> model.Plan:
    if r.levers is None:
        plan = best_plan(float(r.growth))
        if plan is None:
            raise HTTPException(422, "no safe plan keeps every part under the headroom target")
        return plan
    return model.Plan.of(r.levers, r.shards, r.schedulers)


def _evaluate(r: PlanReq) -> dict:
    plan = _plan(r)
    road = model.roadmap(plan, r.growth, r.engineers)
    findings = model.gate(plan)
    return {
        "levers": [i for i in model.LEVERS if i in plan.levers],
        "shards": plan.shards,
        "schedulers": plan.schedulers,
        "findings": findings,
        "components": model.component_util(plan, r.growth),
        "over": model.over(plan, r.growth),
        "eng_weeks": model.eng_weeks(plan.levers),
        "usd_month": model.usd_month(plan, r.growth),
        "roadmap": road,
        "day": model.day_backlog(plan, r.growth),
        "approvable": not findings and not model.over(plan, r.growth) and bool(plan.levers),
        "artifacts": artifacts.render(plan),
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/today")
def today(growth: float = 10) -> dict:
    growth = min(max(growth, 1), 12)
    base = model.Plan()
    rows = model.component_util(base, growth)
    for row, now in zip(rows, model.component_util(base, 1), strict=True):
        row["util_today"] = now["util"]
        row["breaks_month"] = model.breaks_month(row["id"], growth)
    return {
        "components": rows,
        "day": model.day_backlog(base, growth),
        "jobs_per_day": model.JOBS_PER_DAY,
        "headroom": model.HEADROOM,
        "levers": {i: lv.name for i, lv in model.LEVERS.items()},
        "samples": SAMPLES,
    }


@app.post("/api/read")
def read(r: ReadReq, req: Request) -> dict:
    return reader.read(r.text, r.use_llm, _visitor(req))


@app.post("/api/plan")
def plan(r: PlanReq) -> dict:
    return _evaluate(r)


@app.post("/api/memo")
def decision_memo(r: PlanReq, req: Request) -> dict:
    result = _evaluate(r)
    arrivals = {c: model.breaks_month(c, r.growth) for c in
                [x["id"] for x in result["components"]]}
    names = {x["id"]: x["name"].lower() for x in result["components"]}
    first = min((m, c) for c, m in arrivals.items() if m is not None) if any(
        m is not None for m in arrivals.values()) else (None, None)
    facts = {
        "growth": f"{r.growth:g}",
        "first": f"{names[first[1]]} (month {first[0]})" if first[1] else "none in 24 months",
        "eng_weeks": f"{result['eng_weeks']:g}",
        "usd": f"{result['usd_month']}",
        "late": [x["name"] for x in result["roadmap"] if x["late"]],
    }
    return memo.write(facts, r.use_llm, _visitor(req))


@app.post("/api/approve")
def approve(r: PlanReq) -> dict:
    result = _evaluate(r)
    if result["findings"]:
        verdict = "refused: " + "; ".join(f"{f['lever']} needs {f['needs']}" for f in result["findings"])
    elif result["over"]:
        verdict = "refused: over the headroom target: " + ", ".join(result["over"])
    elif not result["levers"]:
        verdict = "refused: empty plan"
    else:
        verdict = "approved for design review (nothing is deployed)"
    log = _audit.setdefault(r.session, [])
    _audit.move_to_end(r.session)
    while len(_audit) > MAX_SESSIONS:
        _audit.popitem(last=False)
    log.append({"at": time.strftime("%H:%M:%S", time.gmtime()), "growth": r.growth,
                "levers": result["levers"], "verdict": verdict})
    del log[:-50]
    return {"approved": verdict.startswith("approved"), "verdict": verdict, "audit": log}


@app.get("/api/eval")
def evaluation() -> dict:
    return run_eval()
