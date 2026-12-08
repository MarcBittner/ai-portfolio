from __future__ import annotations

import secrets
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, evaluate, ledger, llm, terms
from .explain import explain
from .waterfall import DEAL_BY_DEAL, WHOLE_FUND, Terms, allocate, clawback, run

app = FastAPI(title="carry-waterfall-engine")
STATIC = Path(__file__).parent / "static"
MAX_WORKSPACES = 60


class Workspace:
    def __init__(self) -> None:
        self.log = ledger.Log()
        self.proposal: dict | None = None
        self.approved: dict | None = None


SPACES: OrderedDict[str, Workspace] = OrderedDict()


def space(x_workspace: str = Header("default", max_length=64)) -> Workspace:
    if x_workspace not in SPACES:
        SPACES[x_workspace] = Workspace()
        while len(SPACES) > MAX_WORKSPACES:
            SPACES.popitem(last=False)
    SPACES.move_to_end(x_workspace)
    return SPACES[x_workspace]


def visitor(req: Request) -> str:
    return req.headers.get("x-forwarded-for", req.client.host if req.client else "").split(",")[0]


User = Literal["analyst", "controller"]


class ReadIn(BaseModel):
    text: str = Field(min_length=20, max_length=3000)
    user: User = "analyst"


class ApproveIn(BaseModel):
    proposal_id: str
    user: User


class ExplainIn(BaseModel):
    member: str


@app.get("/health")
def health():
    return {"status": "ok", "model_configured": llm.enabled()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def sample():
    return {
        "memos": data.MEMOS,
        "flows": [{"on": f.on.isoformat(), "kind": f.kind, "deal": f.deal, "cents": f.cents}
                  for f in data.FLOWS],
        "team": [{"name": m.name, "points": m.points, "start": m.start.isoformat()}
                 for m in data.TEAM],
    }


@app.post("/api/read")
def read(body: ReadIn, req: Request, ws: Workspace = Depends(space)):
    try:
        out = terms.extract(body.text, visitor(req))
    except llm.LimitReached:
        raise HTTPException(429, "Model limit reached for now. Try again later.") from None
    ws.proposal = {**out, "id": secrets.token_hex(4), "proposed_by": body.user}
    ws.log.append(body.user, "terms proposed", {
        "proposal": ws.proposal["id"], "source": out["source"], "problems": out["problems"],
        "values": {f["field"]: f["value"] for f in out["fields"]}})
    return ws.proposal


@app.post("/api/approve")
def approve(body: ApproveIn, ws: Workspace = Depends(space)):
    p = ws.proposal
    if not p or p["id"] != body.proposal_id:
        raise HTTPException(404, "No such proposal")
    reason = None
    if p["problems"]:
        reason = "Blocked: fix the memo first. " + "; ".join(p["problems"])
    elif body.user == p["proposed_by"]:
        reason = "Refused: the person who proposed the terms cannot approve them."
    elif body.user != "controller":
        reason = "Refused: only the controller approves terms."
    if reason:
        ws.log.append(body.user, "approval refused", {"proposal": p["id"], "reason": reason})
        raise HTTPException(409 if p["problems"] else 403, reason)
    version = ws.approved["version"] + 1 if ws.approved else 1
    ws.approved = {"version": version, "fields": p["fields"], "approved_by": body.user}
    ws.log.append(body.user, "terms approved", {"proposal": p["id"], "version": version})
    return ws.approved


def _approved(ws: Workspace) -> Terms:
    if not ws.approved:
        raise HTTPException(409, "No approved terms yet. Read a memo and approve it first.")
    return terms.to_terms(ws.approved["fields"])


@app.post("/api/run")
def calculate(ws: Workspace = Depends(space)):
    t = _approved(ws)
    result = run(t, data.FLOWS)
    alloc = allocate(result, data.TEAM)
    compare = {}
    for s in (WHOLE_FUND, DEAL_BY_DEAL):
        compare[s] = run(Terms(t.carry_pct, t.hurdle_pct, t.catchup_pct, s), data.FLOWS)["gp_total"]
    ws.log.append("engine", "waterfall run", {
        "version": ws.approved["version"], "gp_total": result["gp_total"],
        "lp_total": result["lp_total"]})
    return {**result, **alloc, "compare": compare, "version": ws.approved["version"],
            "clawback": clawback(t, data.FLOWS) if t.structure == DEAL_BY_DEAL else 0}


@app.post("/api/explain")
def why(body: ExplainIn, req: Request, ws: Workspace = Depends(space)):
    result = run(_approved(ws), data.FLOWS)
    alloc = allocate(result, data.TEAM)
    if body.member not in alloc["members"]:
        raise HTTPException(404, "Unknown member")
    try:
        return explain(result, alloc, body.member, visitor(req))
    except llm.LimitReached:
        raise HTTPException(429, "Model limit reached for now. Try again later.") from None


@app.get("/api/audit")
def audit(ws: Workspace = Depends(space)):
    rows = ws.log.rows()
    return {"entries": rows, "chain": ledger.verify(rows)}


@app.post("/api/tamper")
def tamper(ws: Workspace = Depends(space)):
    rows = ws.log.rows()
    if not rows:
        raise HTTPException(409, "The log is empty")
    target = rows[len(rows) // 2]
    target["payload"] = {**target["payload"], "edited": "behind the application's back"}
    return {"copy": ledger.verify(rows), "live": ledger.verify(ws.log.rows())}


@lru_cache(maxsize=1)
def _report() -> dict:
    return evaluate.report()


@app.get("/api/eval")
def run_eval():
    return _report()
