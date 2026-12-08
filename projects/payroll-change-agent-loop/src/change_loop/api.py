"""FastAPI service. A model-written patch is data to check, never code to run."""

import hashlib
import json
import time
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from change_loop import __version__, agent, engine, evalrun, llm, tickets

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="payroll-change-agent-loop", version=__version__)
RUNS: dict[str, dict] = {}
AUDIT: list[dict] = []
_eval: dict = {}


class RunReq(BaseModel):
    ticket_id: str
    text: str = Field(default="", max_length=800)
    mode: str = "model"
    sabotage: bool = False


class ApproveReq(BaseModel):
    run_id: str
    approver: str = Field(default="reviewer", max_length=40)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/tickets")
def list_tickets():
    return [tickets.public(t) for t in tickets.TICKETS]


@app.get("/api/rules/{country}")
def rules(country: str):
    if country not in engine.RULES:
        raise HTTPException(404, "unknown country")
    return {"country": country, "rules": engine.RULES[country], "note": engine.ILLUSTRATIVE}


@app.post("/api/run")
def run(req: RunReq, x_visitor_id: str = Header(default="")):
    t = tickets.BY_ID.get(req.ticket_id)
    if not t:
        raise HTTPException(404, "unknown ticket")
    if req.mode not in ("model", "scripted"):
        raise HTTPException(422, "mode must be model or scripted")
    text = req.text.strip() or t["text"]
    if req.mode == "scripted" and text != t["text"]:
        raise HTTPException(409, "the scripted proposer only knows the built-in wording; use the model for edited tickets")
    res = agent.run(t["id"], text, req.mode, req.sabotage, x_visitor_id)
    RUNS[res["id"]] = res
    while len(RUNS) > 100:
        RUNS.pop(next(iter(RUNS)))
    return res


@app.post("/api/approve")
def approve(req: ApproveReq):
    r = RUNS.get(req.run_id)
    if not r:
        raise HTTPException(404, "unknown run")
    if r["status"] != "READY_FOR_REVIEW":
        raise HTTPException(409, "only a run that passed every check can be approved")
    if r["approved"]:
        raise HTTPException(409, "already approved")
    r["approved"] = True
    prev = AUDIT[-1]["hash"] if AUDIT else "0" * 16
    entry = {"at": time.strftime("%H:%M:%S", time.gmtime()), "run": r["id"], "ticket": r["ticket"],
             "approver": req.approver, "patch": r["patch"], "prev": prev}
    entry["hash"] = hashlib.sha256((prev + json.dumps(entry, sort_keys=True)).encode()).hexdigest()[:16]
    AUDIT.append(entry)
    return entry


@app.get("/api/audit")
def audit():
    return AUDIT[-20:]


@app.get("/api/eval")
def eval_report():
    if not _eval:
        _eval.update(evalrun.report())
    return _eval


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
