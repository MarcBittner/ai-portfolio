from __future__ import annotations

import time
from collections import deque
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agents, review, rollout

app = FastAPI(title="platform-change-release-gate", version="0.1.0")
STATIC = Path(__file__).parent / "static"
AUDIT: deque[dict[str, Any]] = deque(maxlen=200)


def _log(kind: str, subject: str, outcome: str) -> None:
    AUDIT.appendleft({"t": time.strftime("%H:%M:%S", time.gmtime()), "kind": kind, "subject": subject, "outcome": outcome})


class PlanReq(BaseModel):
    plan: dict[str, Any] = Field(default_factory=dict)


class RolloutReq(BaseModel):
    step: int = Field(ge=0, le=100)
    err_5m: float = Field(ge=0, le=1)
    err_1h: float = Field(ge=0, le=1)
    p95_ms: float = Field(ge=0, le=60_000)
    budget_left: float = Field(ge=0, le=1)


class CallReq(BaseModel):
    agent: str = Field(max_length=60)
    tool: str = Field(max_length=60)
    env: str = Field(max_length=20)
    input: str = Field(default="", max_length=4000)
    approved: bool = False


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/plan/seed")
def plan_seed() -> dict[str, Any]:
    return review.seed_plan()


@app.post("/api/plan/review")
def plan_review(req: PlanReq) -> dict[str, Any]:
    try:
        out = review.review_plan(req.plan)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    _log("plan", f"{out['resources']} resources", out["verdict"])
    return out


@app.get("/api/rollout/scenarios")
def scenarios() -> dict[str, Any]:
    return rollout.SCENARIOS


@app.post("/api/rollout/decide")
def rollout_decide(req: RolloutReq) -> dict[str, Any]:
    out = rollout.decide(req.step, req.err_5m, req.err_1h, req.p95_ms, req.budget_left)
    _log("rollout", f"{req.step}% canary", out["action"])
    return out


@app.get("/api/agents/samples")
def agent_samples() -> list[dict[str, Any]]:
    return agents.SAMPLES


@app.post("/api/agents/check")
def agent_check(req: CallReq) -> dict[str, Any]:
    out = agents.check(req.model_dump(), approved=req.approved)
    _log("agent", f"{req.agent} {req.tool} in {req.env}", out["decision"])
    return out


@app.get("/api/audit")
def audit() -> list[dict[str, Any]]:
    return list(AUDIT)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
