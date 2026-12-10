from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import evaluate, hcl, llm, model, rules
from .samples import SAMPLES

app = FastAPI(title="Patient database Terraform gate")
AUDIT: list[dict] = []


class PlanIn(BaseModel):
    plan: dict


class ApproveIn(PlanIn):
    approver: str = ""


def _checked(plan: dict) -> dict:
    if len(str(plan)) > 100_000:
        raise HTTPException(413, "plan too large for this demo")
    try:
        return rules.review(plan)
    except rules.BadPlan as exc:
        raise HTTPException(422, str(exc)) from exc


def _visitor(request: Request) -> str:
    return request.client.host if request.client else ""


def _with_diff(plan: dict, result: dict) -> dict:
    if "plan" in result:
        result["diff"] = hcl.diff(plan, result["plan"])
    return result


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "llm_gateway": llm.configured()}


@app.get("/api/samples")
def samples() -> dict:
    return SAMPLES


@app.post("/api/review")
def review(body: PlanIn) -> dict:
    return _checked(body.plan)


@app.post("/api/fix")
def fix(body: PlanIn) -> dict:
    _checked(body.plan)
    edits = rules.draft_fix(body.plan)
    if not edits:
        raise HTTPException(409, "No safe code edit exists for this plan. A person has to change the approach.")
    return _with_diff(body.plan, {**rules.verify(body.plan, edits), "edits": edits, "source": "drafted by code, re-checked by the gate"})


@app.post("/api/bad-fix")
def bad_fix(body: PlanIn) -> dict:
    _checked(body.plan)
    edits = rules.draft_fix(body.plan)
    if not edits:
        raise HTTPException(409, "No fix to tamper with on this plan.")
    first = next(iter(edits))
    edits[first] = {**edits[first], "deletion_protection": False}
    return {**rules.verify(body.plan, edits), "edits": edits, "source": "a deliberately bad proposal: the fix, plus deletion protection switched off"}


@app.post("/api/model-fix")
def model_fix(body: PlanIn, request: Request) -> dict:
    _checked(body.plan)
    return _with_diff(body.plan, model.propose(body.plan, _visitor(request)))


@app.post("/api/note")
def note(body: PlanIn, request: Request) -> dict:
    _checked(body.plan)
    return model.note(body.plan, _visitor(request))


@app.post("/api/approve")
def approve(body: ApproveIn) -> dict:
    r = _checked(body.plan)
    if r["findings"]:
        ok, why = False, f"Refused: {len(r['findings'])} problem(s) still open. A blocked plan cannot be approved."
    elif not body.approver.strip():
        ok, why = False, "Refused: an approver name is required."
    else:
        ok, why = True, "Approved to apply."
    AUDIT.append({"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "approver": body.approver[:40], "result": why})
    del AUDIT[:-20]
    return {"approved": ok, "message": why}


@app.get("/api/audit")
def audit() -> list:
    return AUDIT[::-1]


@app.get("/api/eval")
def eval_() -> dict:
    return evaluate.run()
