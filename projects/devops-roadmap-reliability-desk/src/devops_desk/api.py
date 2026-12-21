from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from devops_desk import __version__, engine, llm, narrative, ops
from devops_desk.bad import BAD_PLANS
from devops_desk.domain import BY_ID, CHANGES, DISCIPLINE_LABEL, INITIATIVES, SBY_ID, SCENARIOS, capacity

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="devops-roadmap-reliability-desk", version=__version__)


def _s(sid: str) -> dict:
    if sid not in SBY_ID:
        raise HTTPException(404, f"unknown scenario {sid!r}")
    return SBY_ID[sid]


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _full_plan(sid: str) -> dict:
    s = _s(sid)
    plan = engine.plan(s)
    card = ops.scorecard(plan["order"])
    dora_data = ops.dora(plan["order"])
    plan["ops"] = card
    plan["dora"] = dora_data
    return plan


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "version": __version__, "scenarios": len(SCENARIOS), "llm_gateway": llm.enabled()}


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [{**s, "capacity": capacity(s)} for s in SCENARIOS]


@app.get("/api/initiatives")
def initiatives() -> list[dict]:
    return [
        {
            "id": i["id"],
            "name": i["name"],
            "discipline": i["discipline"],
            "discipline_label": DISCIPLINE_LABEL[i["discipline"]],
            "kind": i["kind"],
            "effort": i["effort"],
            "deps": i["deps"],
            "decision": engine.decision(i),
        }
        for i in INITIATIVES
    ]


@app.get("/api/changes")
def changes() -> list[dict]:
    return CHANGES


class PlanReq(BaseModel):
    scenario: str


@app.post("/api/plan")
def plan(req: PlanReq) -> dict:
    return _full_plan(req.scenario)


class CheckReq(BaseModel):
    scenario: str
    picks: list[str]


@app.post("/api/check")
def check(req: CheckReq) -> dict:
    try:
        return {"accepted": True, **engine.check(_s(req.scenario), req.picks), "reason": ""}
    except engine.Rejected as exc:
        return {"accepted": False, "reason": str(exc)}


class DeliveryReq(BaseModel):
    scenario: str
    change: str


@app.post("/api/delivery")
def delivery(req: DeliveryReq) -> dict:
    p = engine.plan(_s(req.scenario))
    try:
        return ops.delivery_path(p["order"], req.change)
    except KeyError:
        raise HTTPException(404, f"unknown change {req.change!r}") from None


class BriefReq(BaseModel):
    scenario: str
    use_llm: bool = False


@app.post("/api/brief")
def brief(req: BriefReq, request: Request) -> dict:
    p = _full_plan(req.scenario)
    return narrative.brief(p, p["ops"], p["dora"], req.use_llm, _visitor(request))


@app.get("/api/bad-plans")
def bad_plans() -> list[dict]:
    return [{**b, "names": [BY_ID[p]["name"] for p in b["picks"]]} for b in BAD_PLANS]


@app.get("/")
def index() -> HTMLResponse:
    return HTMLResponse((STATIC / "index.html").read_text(encoding="utf-8"))
