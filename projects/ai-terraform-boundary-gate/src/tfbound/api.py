from __future__ import annotations

import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import audit, boundary, evaluate, llm, model, rules
from .samples import SAMPLES, plan_for

app = FastAPI(title="AI Terraform change gate")


class PlanIn(BaseModel):
    plan: dict


class ApproveIn(PlanIn):
    approver: str = Field("", max_length=80)


class AskIn(BaseModel):
    text: str = Field(min_length=3, max_length=300)


def _checked(plan: dict) -> dict:
    if len(str(plan)) > 50_000:
        raise HTTPException(413, "plan too large for this demo")
    try:
        return {**rules.review(plan), "diff": rules.render(plan)}
    except rules.BadPlan as exc:
        raise HTTPException(422, str(exc)) from exc


def _visitor(request: Request) -> str:
    return request.client.host if request.client else ""


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "llm_gateway": llm.configured()}


@app.get("/api/samples")
def samples() -> dict:
    return {k: {"title": v["title"], "request": v["request"], "safer": v.get("safer"), "plan": plan_for(k)} for k, v in SAMPLES.items()}


@app.get("/api/boundary")
def get_boundary() -> dict:
    return {"role": boundary.ROLE, "policy": boundary.BOUNDARY}


@app.post("/api/ask")
def ask(body: AskIn, request: Request) -> dict:
    return model.pick(body.text, _visitor(request))


@app.post("/api/review")
def review(body: PlanIn) -> dict:
    r = _checked(body.plan)
    audit.record(boundary.ROLE, "proposed: blocked" if r["verdict"] == "blocked" else "proposed: waiting for a person", body.plan)
    return r


@app.post("/api/explain")
def explain(body: PlanIn, request: Request) -> dict:
    _checked(body.plan)
    return model.explain(body.plan, _visitor(request))


@app.post("/api/approve")
def approve(body: ApproveIn) -> dict:
    r = _checked(body.plan)
    name = body.approver.strip()
    if r["verdict"] == "blocked":
        ok, why = False, "Refused: this change is blocked. A name does not override the gate."
    elif not name:
        ok, why = False, "Refused: an approver name is required."
    elif re.search(r"assistant|claude|\bai\b|\bbot\b", name, re.I):
        ok, why = False, "Refused: the assistant cannot approve its own change."
    else:
        ok, why = True, "Approved to apply."
    audit.record(name or "(no name)", "approved" if ok else "approval refused", body.plan)
    return {"approved": ok, "message": why}


@app.get("/api/audit")
def get_audit() -> dict:
    log = list(audit.LOG)
    return {"intact": audit.intact(log), "entries": log[::-1][:12]}


@app.get("/api/eval")
def get_eval() -> dict:
    return evaluate.run()
