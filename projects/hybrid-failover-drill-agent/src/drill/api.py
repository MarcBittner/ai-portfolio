from __future__ import annotations

import os
import secrets
import time
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, gate, planner
from .scenarios import BY_ID, SCENARIOS

HERE = Path(__file__).parent
DEPLOY = Path(os.environ.get("DEPLOY_DIR", HERE.parents[1] / "deploy"))
MAX_DRILLS = 200

app = FastAPI(title="Hybrid failover drill agent")
drills: OrderedDict[str, dict] = OrderedDict()


class Probes(BaseModel):
    onprem_internal: str = Field(pattern="^(ok|fail)$")
    external_east: str = Field(pattern="^(ok|fail)$")
    external_west: str = Field(pattern="^(ok|fail)$")


class Vault(BaseModel):
    sealed: bool
    secret_synced: bool


class Signals(BaseModel):
    service: str = Field(max_length=60)
    rpo_limit_s: int = Field(ge=0, le=86400)
    probes: Probes
    error_rate_pct: float = Field(ge=0, le=100)
    db_replica_lag_s: int = Field(ge=0, le=86400)
    vault_dr: Vault
    config_drift: list[str] = Field(max_length=10)
    dr_cluster_ready_nodes: int = Field(ge=0, le=100)
    logs: list[str] = Field(max_length=10)


class DrillRequest(BaseModel):
    scenario: str | None = None
    signals: Signals | None = None


class Approval(BaseModel):
    approver: str = Field(min_length=2, max_length=60)
    approve: bool


def _event(drill: dict, who: str, what: str) -> None:
    drill["audit"].append({"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "who": who, "what": what})


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return [{k: s[k] for k in ("id", "title", "story", "signals")} for s in SCENARIOS]


@app.post("/api/drills")
def start(body: DrillRequest, request: Request):
    if body.signals:
        sig = body.signals.model_dump()
        if any(len(line) > 200 for line in sig["logs"] + sig["config_drift"]):
            raise HTTPException(422, "log and drift lines are limited to 200 characters")
    elif body.scenario in BY_ID:
        sig = BY_ID[body.scenario]["signals"]
    else:
        raise HTTPException(404, "unknown scenario")
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0]
    proposal = planner.plan(sig, visitor)
    verdict = gate.review(sig, proposal["steps"])
    drill = {"id": secrets.token_hex(6), "signals": sig, "proposal": proposal, "gate": verdict,
             "status": "awaiting_approval" if verdict["final"] else "held", "run": None, "audit": []}
    _event(drill, "agent", f"proposed {len(proposal['steps'])} steps ({proposal['source']})")
    refused = sum(not v["allowed"] for v in verdict["verdicts"])
    _event(drill, "gate", f"decision {verdict['decision']}; refused {refused}, added {len(verdict['added'])}")
    drills[drill["id"]] = drill
    while len(drills) > MAX_DRILLS:
        drills.popitem(last=False)
    return drill


@app.post("/api/drills/{drill_id}/approval")
def approve(drill_id: str, body: Approval):
    drill = drills.get(drill_id)
    if not drill:
        raise HTTPException(404, "unknown drill")
    if drill["status"] != "awaiting_approval":
        raise HTTPException(409, f"drill is {drill['status']}; nothing to approve")
    if not body.approve:
        drill["status"] = "rejected"
        _event(drill, body.approver, "rejected the plan")
        return drill
    _event(drill, body.approver, "approved the gated plan")
    drill["run"] = gate.execute(drill["signals"], drill["gate"]["final"])
    drill["status"] = "executed"
    _event(drill, "runner", f"simulated run finished, RTO {drill['run']['rto_s']}s")
    return drill


@app.get("/api/eval")
def eval_report():
    return evaluate.run()


def _artifacts() -> dict[str, Path]:
    return {str(p.relative_to(DEPLOY)): p for p in sorted(DEPLOY.rglob("*"))
            if p.is_file() and not any(part.startswith(".terraform") for part in p.relative_to(DEPLOY).parts)}


@app.get("/api/artifacts")
def artifacts():
    return {name: path.read_text() for name, path in _artifacts().items()}
