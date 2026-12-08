from __future__ import annotations

import os
import threading
from contextlib import asynccontextmanager
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evaluate, service
from .planner import plan
from .scenarios import SCENARIOS

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=lambda: [plan(s) for s in SCENARIOS], daemon=True).start()
    yield


app = FastAPI(title="worker-autoscaler-goodput-desk", docs_url=None, redoc_url=None, lifespan=lifespan)


class ScenarioIn(BaseModel):
    scenario: str = "agent-burst"


class AdviseIn(ScenarioIn):
    goal: str = Field(default="", max_length=400)


class ChangesIn(ScenarioIn):
    changes: dict


class DecideIn(ChangesIn):
    approver: str = Field(default="", max_length=80)
    hash: str = Field(default="", max_length=32)
    decision: str = Field(default="approve", pattern="^(approve|reject)$")


class RunwayIn(BaseModel):
    peak: int = Field(ge=1, le=10000)
    quota: int = Field(ge=1, le=10000)
    growth_pct: float = Field(ge=0, le=100)
    lead_weeks: int = Field(ge=0, le=104)


@app.exception_handler(service.Refused)
async def _refused(_: Request, exc: service.Refused):
    return JSONResponse({"error": str(exc)}, status_code=409)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 4000:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _known(scenario: str) -> str:
    if scenario not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return scenario


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return {"scenarios": [{"id": s.id, "title": s.title, "blurb": s.blurb, "kind": s.kind, "quota": s.quota, "budget_per_hour": s.budget_per_hour,
                           "goal": s.goal, "policy": asdict(s.current), "tenants": [asdict(t) for t in s.tenants]} for s in SCENARIOS.values()]}


@app.post("/api/run")
def run(body: ScenarioIn):
    return service.current_result(_known(body.scenario))


@app.post("/api/advise")
def advise(body: AdviseIn, request: Request):
    return service.advise(_known(body.scenario), body.goal, _visitor(request))


@app.post("/api/check")
def check(body: ChangesIn):
    return service.evaluate_changes(SCENARIOS[_known(body.scenario)], body.changes)


@app.post("/api/decide")
def decide(body: DecideIn):
    return service.decide(_known(body.scenario), body.changes, body.approver, body.hash, body.decision)


@app.get("/api/audit")
def audit():
    return {"entries": service.audit_log()}


@app.post("/api/postmortem")
def postmortem(body: ScenarioIn, request: Request):
    return service.postmortem(_known(body.scenario), _visitor(request))


@app.post("/api/runway")
def runway(body: RunwayIn):
    return service.runway(body.peak, body.quota, body.growth_pct, body.lead_weeks)


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluate.run()


@app.get("/api/eval")
def run_eval():
    return _eval()
