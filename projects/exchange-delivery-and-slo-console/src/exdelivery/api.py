from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import actions, agent, evaluate, llm, planreview, postmortem, rollout, tools
from .telemetry import CLASS_TITLES, CLASSES, GUIDED, SEED_COUNT, get

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="exchange-delivery-and-slo-console", docs_url=None, redoc_url=None)
LEDGER = actions.Ledger()


class DecideIn(BaseModel):
    sid: str = Field(default="anon", max_length=64)
    action_id: str = Field(max_length=80)
    decision: str = Field(pattern="^(approve|reject)$")
    approver: str = Field(default="", max_length=60)


class NarrateIn(BaseModel):
    kind: str = Field(pattern="^(rollout|investigation|postmortem)$")
    id: str = Field(max_length=80)
    sid: str = Field(default="anon", max_length=64)


@app.exception_handler(actions.ApprovalError)
async def _approval(_: Request, exc: actions.ApprovalError):
    return JSONResponse({"error": str(exc)}, status_code=422)


def _scenario(sid: str):
    try:
        return get(sid)
    except KeyError:
        raise HTTPException(404, "unknown incident") from None


@lru_cache(maxsize=64)
def _investigate(sid: str) -> dict:
    return agent.investigate(get(sid))


def _view(sid: str, session: str) -> dict:
    s = _scenario(sid)
    inv = _investigate(sid)
    acts = [{**a, "status": LEDGER.status(session, a["id"])} for a in actions.propose(s, inv["conclusion"]["root_cause"])]
    start = max(0, s.ta - 30)
    chart = {"minutes": list(range(start, s.ta + 1)), "p99_ms": s.series["p99_ms"][start : s.ta + 1], "alert_minute": s.ta, "objective_ms": 40.0}
    return {**inv, "actions": acts, "chart": chart}


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/catalog")
def catalog():
    return {
        "rollouts": [{"id": k, "title": v["title"], "strategy": v["strategy"], "guided": k in rollout.GUIDED} for k, v in rollout.SCENARIOS.items()],
        "incidents": [{"id": f"{c}-{n}", "class": c, "title": CLASS_TITLES[c], "guided": f"{c}-{n}" in GUIDED} for c in CLASSES for n in range(1, SEED_COUNT + 1)],
        "plans": [{"id": k, "title": v["title"]} for k, v in planreview.PLANS.items()],
    }


@app.get("/api/rollout/{name}")
def run_rollout(name: str):
    if name not in rollout.SCENARIOS:
        raise HTTPException(404, "unknown rollout")
    return rollout.run(name)


@app.get("/api/incident/{sid}")
def incident(sid: str, session: str = Query(default="anon", max_length=64)):
    return _view(sid, session)


@app.get("/api/evidence/{sid}/{eid:path}")
def evidence(sid: str, eid: str):
    try:
        return tools.resolve(_scenario(sid), eid)
    except KeyError:
        raise HTTPException(404, "unknown evidence id") from None


@app.post("/api/incident/{sid}/decide")
def decide(sid: str, body: DecideIn):
    s = _scenario(sid)
    acts = {a["id"]: a for a in actions.propose(s, _investigate(sid)["conclusion"]["root_cause"])}
    if body.action_id not in acts:
        raise HTTPException(404, "no such proposed action")
    entry = LEDGER.decide(body.sid, acts[body.action_id], body.decision, body.approver)
    return {"audit_entry": entry, "audit": LEDGER.audit(body.sid)}


@app.get("/api/audit")
def audit(session: str = Query(default="anon", max_length=64)):
    return {"audit": LEDGER.audit(session)}


@app.get("/api/postmortem/{sid}")
def postmortem_draft(sid: str, session: str = Query(default="anon", max_length=64)):
    s = _scenario(sid)
    inv = _investigate(sid)
    decided = next((a["description"] for a in actions.propose(s, inv["conclusion"]["root_cause"]) if LEDGER.status(session, a["id"]).startswith("executed")), None)
    return postmortem.draft(s, inv, decided)


@app.get("/api/plan/{plan_id}")
def plan(plan_id: str):
    if plan_id not in planreview.PLANS:
        raise HTTPException(404, "unknown plan")
    return planreview.review(plan_id)


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluate.run()


@app.get("/api/eval")
def eval_report():
    return _eval()


@app.post("/api/narrate")
def narrate(body: NarrateIn, request: Request):
    if body.kind == "rollout":
        if body.id not in rollout.SCENARIOS:
            raise HTTPException(404, "unknown rollout")
        facts, template = llm.rollout_facts(rollout.run(body.id))
    else:
        s = _scenario(body.id)
        inv = _investigate(body.id)
        if body.kind == "investigation":
            facts, template = llm.investigation_facts(inv)
        else:
            facts, template = llm.postmortem_facts(postmortem.draft(s, inv))
    visitor = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    note = llm.narrate(facts, template, visitor)
    return {"text": note.text, "tier": note.tier, "label": note.label, "grounded": note.grounded}
