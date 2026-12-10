from __future__ import annotations

import os
import secrets
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, budget, change, evaluate, gate
from .world import BY_ID, REGIONS, SCENARIOS

HERE = Path(__file__).parent
DEPLOY = Path(os.environ.get("DEPLOY_DIR", HERE.parents[1] / "deploy"))
MAX_DRILLS = 200

app = FastAPI(title="Clearing platform failover drill")
drills: OrderedDict[str, dict] = OrderedDict()


class DrillRequest(BaseModel):
    scenario: str
    target: str | None = None
    aurora_replica_lag_s: int | None = Field(default=None, ge=0, le=86400)
    order_error_pct: float | None = Field(default=None, ge=0, le=100)


class Approval(BaseModel):
    approver: str = Field(min_length=2, max_length=60)
    approve: bool


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0]


def _get(drill_id: str) -> dict:
    drill = drills.get(drill_id)
    if not drill:
        raise HTTPException(404, "unknown drill; run it again")
    return drill


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/world")
def world():
    return {"regions": REGIONS, "scenarios": [{k: s[k] for k in ("id", "title", "story", "signals")} for s in SCENARIOS]}


@app.post("/api/drills")
def start(body: DrillRequest, request: Request):
    if body.scenario not in BY_ID:
        raise HTTPException(404, "unknown scenario")
    sig = dict(BY_ID[body.scenario]["signals"])
    if body.target:
        if body.target not in REGIONS or body.target == sig["region"]:
            raise HTTPException(422, "target must be a different known region")
        sig["target"] = body.target
    for key in ("aurora_replica_lag_s", "order_error_pct"):
        if getattr(body, key) is not None:
            sig[key] = getattr(body, key)
    proposal = agent.plan(sig, _visitor(request))
    verdict = gate.review(sig, proposal["steps"])
    record: list[dict] = []
    refused = sum(not v["allowed"] for v in verdict["verdicts"])
    change.append(record, "proposed", proposal["source"], f"{len(proposal['steps'])} steps")
    change.append(record, "risk assessed", "gate",
                  f"{verdict['decision']}, risk {verdict['risk']}, refused {refused}, added {len(verdict['added'])}")
    drill = {"id": secrets.token_hex(6), "signals": sig, "proposal": proposal, "gate": verdict, "record": record,
             "oncall": budget.commander(sig["incident_utc_hour"]), "status": "awaiting_approval", "result": None,
             "review": None}
    drills[drill["id"]] = drill
    while len(drills) > MAX_DRILLS:
        drills.popitem(last=False)
    return drill


@app.post("/api/drills/{drill_id}/approval")
def approve(drill_id: str, body: Approval):
    drill = _get(drill_id)
    if drill["status"] != "awaiting_approval":
        raise HTTPException(409, f"drill is {drill['status']}; nothing to approve")
    record, sig, final = drill["record"], drill["signals"], drill["gate"]["final"]
    if not body.approve:
        drill["status"] = "rejected"
        change.append(record, "rejected", body.approver, "plan not run")
        change.append(record, "closed", "gate", "no change made")
        return drill
    change.append(record, "approved", body.approver, f"{len(final)} gated steps")
    steps = budget.timeline(final)
    change.append(record, "executed", "runner", f"simulated, finished at minute {steps[-1]['done_at_min']}")
    drill["result"] = {"timeline": steps, "tenants": budget.report(sig, final), "compare": budget.compare(sig, final),
                       "data_loss_s": budget.data_loss_s(sig, final)}
    ok = drill["result"]["data_loss_s"] <= sig["rpo_limit_s"]
    change.append(record, "validated", "gate", "data loss within limit" if ok else "data loss over limit")
    change.append(record, "closed", "gate", "review due")
    drill["status"] = "closed"
    drill["record_intact"] = change.verify(record)
    return drill


@app.post("/api/drills/{drill_id}/review")
def write_review(drill_id: str, request: Request):
    drill = _get(drill_id)
    if drill["status"] != "closed":
        raise HTTPException(409, "approve and run the drill first")
    if not drill["review"]:
        facts = budget.facts(drill["signals"], drill["gate"]["final"])
        drill["review"] = {**agent.review(facts, _visitor(request)), "facts": facts}
    return drill["review"]


@app.get("/api/eval")
def eval_report():
    return evaluate.run()


@app.get("/api/artifacts")
def artifacts():
    return {str(p.relative_to(DEPLOY)): p.read_text() for p in sorted(DEPLOY.rglob("*"))
            if p.is_file() and not any(part.startswith(".terraform") for part in p.relative_to(DEPLOY).parts)}
