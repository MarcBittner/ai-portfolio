from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import evaluate, llm
from .drill import THRESHOLD, drill
from .narrate import note
from .rules import BadPlan, review
from .samples import SAMPLES

app = FastAPI(title="Terraform change rollback gate")
AUDIT: list[dict] = []


class PlanIn(BaseModel):
    plan: dict


class ApproveIn(PlanIn):
    approver: str = ""
    met: list[str] = []


def _review(p: dict):
    if len(str(p)) > 200_000:
        raise HTTPException(413, "plan too large for this demo")
    try:
        return review(p)
    except BadPlan as exc:
        raise HTTPException(422, str(exc)) from exc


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
def do_review(body: PlanIn) -> dict:
    return _review(body.plan).as_dict()


@app.post("/api/note")
def do_note(body: PlanIn, request: Request) -> dict:
    return note(_review(body.plan), visitor=request.client.host if request.client else "")


@app.post("/api/drill")
def do_drill(body: PlanIn) -> dict:
    r = _review(body.plan)
    if r.strategy == "none":
        raise HTTPException(409, "There is no rollback to rehearse: this change destroys data.")
    return {"threshold": THRESHOLD, "steps": drill(r)}


@app.post("/api/approve")
def approve(body: ApproveIn) -> dict:
    r = _review(body.plan)
    missing = [p for p in r.preconditions if p not in body.met]
    if r.verdict == "block":
        ok, why = False, "Refused: a blocked plan cannot be approved. Change the plan."
    elif missing:
        ok, why = False, "Refused: still missing " + "; ".join(m[0].lower() + m[1:] for m in missing) + "."
    elif r.verdict == "needs-approval" and not body.approver.strip():
        ok, why = False, "Refused: an approver name is required."
    else:
        ok, why = True, f"Approved to apply. Rollback on file: {r.as_dict()['strategy_name']}."
    AUDIT.append({"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "approver": body.approver[:40], "verdict": r.verdict, "result": why})
    del AUDIT[:-20]
    return {"approved": ok, "message": why}


@app.get("/api/audit")
def audit() -> list:
    return AUDIT[::-1]


@app.get("/api/eval")
def eval_() -> dict:
    return evaluate.run()
