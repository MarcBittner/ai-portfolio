from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from roadmap import __version__, engine
from roadmap.bad import BAD_PLANS
from roadmap.domain import BY_ID, INITIATIVES, SBY_ID, SCENARIOS, capacity

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="platform-roadmap-environment-planner", version=__version__)


def _s(sid: str) -> dict:
    if sid not in SBY_ID:
        raise HTTPException(404, f"unknown scenario {sid!r}")
    return SBY_ID[sid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "scenarios": len(SCENARIOS)}


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [{**s, "capacity": capacity(s)} for s in SCENARIOS]


@app.get("/api/initiatives")
def initiatives() -> list[dict]:
    return [{"id": i["id"], "name": i["name"], "kind": i["kind"], "effort": i["effort"], "deps": i["deps"],
             "decision": engine.decision(i)} for i in INITIATIVES]


class PlanReq(BaseModel):
    scenario: str


@app.post("/api/plan")
def plan(req: PlanReq) -> dict:
    return engine.plan(_s(req.scenario))


class CheckReq(BaseModel):
    scenario: str
    picks: list[str]


@app.post("/api/check")
def check(req: CheckReq) -> dict:
    try:
        return {"accepted": True, **engine.check(_s(req.scenario), req.picks), "reason": ""}
    except engine.Rejected as exc:
        return {"accepted": False, "reason": str(exc)}


@app.get("/api/bad-plans")
def bad_plans() -> list[dict]:
    return [{**b, "names": [BY_ID[p]["name"] for p in b["picks"]]} for b in BAD_PLANS]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
