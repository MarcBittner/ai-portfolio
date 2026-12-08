"""FastAPI service: cases, tuning runs, approvals and the one-page UI. State is in memory."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from qtune import __version__, advisor, db, evaluate, llm
from qtune.cases import BAD_PROPOSALS, BY_ID, CASES
from qtune.narrate import tune
from qtune.verify import Rejected, verify

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="member-api-query-tuner", version=__version__)
_base = db.build()
_audit: list[dict] = []
_runs: dict[str, dict] = {}
_eval: dict = {}

def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _case(cid: str):
    if cid not in BY_ID:
        raise HTTPException(404, f"unknown case {cid!r}")
    return BY_ID[cid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "cases": len(CASES),
            "gateway": llm.configured()}


@app.get("/api/cases")
def cases() -> list[dict]:
    return [{"id": c.id, "title": c.title, "endpoint": c.endpoint, "blurb": c.blurb,
             "sql": c.sql, "guided": c.guided} for c in CASES]


class TuneReq(BaseModel):
    case: str
    use_model: bool = False


@app.post("/api/tune")
def run_tune(req: TuneReq, request: Request) -> dict:
    case = _case(req.case)
    out = tune(_base, case, req.use_model, _visitor(request))
    chosen = out["chosen"]
    result = out[chosen]["result"] if chosen else None
    if result and result["index"]:
        result["migration"] = advisor.migration_plan(result["index"], result["rollup"])
    elif result:
        result["migration"] = advisor.migration_plan(None, result["rollup"])
    out["id"] = f"r{len(_runs) + 1}"
    out["decision"] = None
    _runs[out["id"]] = out
    if len(_runs) > 200:
        _runs.pop(next(iter(_runs)))
    return out


@app.get("/api/bad-proposals")
def bad_proposals() -> list[dict]:
    return BAD_PROPOSALS


class BadReq(BaseModel):
    id: str


@app.post("/api/bad-proposals")
def try_bad(req: BadReq) -> dict:
    bad = next((b for b in BAD_PROPOSALS if b["id"] == req.id), None)
    if not bad:
        raise HTTPException(404, "unknown proposal")
    try:
        verify(_base, BY_ID[bad["case"]], bad["proposal"])
    except Rejected as exc:
        return {**bad, "accepted": False, "reason": str(exc)}
    return {**bad, "accepted": True, "reason": ""}


class Decision(BaseModel):
    run: str
    approve: bool


@app.post("/api/decide")
def decide(d: Decision) -> dict:
    run = _runs.get(d.run)
    if not run or not run["chosen"]:
        raise HTTPException(404, "unknown run or nothing to approve")
    if run["decision"]:
        raise HTTPException(409, "already decided")
    run["decision"] = "approved" if d.approve else "rejected"
    entry = {"at": time.strftime("%H:%M:%S", time.gmtime()), "case": run["case"],
             "decision": run["decision"], "simulated": True,
             "steps": len(run[run["chosen"]]["result"]["migration"]) if d.approve else 0}
    _audit.append(entry)
    return entry


@app.get("/api/audit")
def audit() -> list[dict]:
    return _audit[-50:]


@app.get("/api/eval")
def get_eval() -> dict:
    if not _eval:
        _eval.update(evaluate.run(_base, BAD_PROPOSALS))
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
