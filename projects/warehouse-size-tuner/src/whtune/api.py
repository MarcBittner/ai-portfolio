"""FastAPI service: warehouses, tuning runs, approvals and the one-page UI. State is in memory."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from whtune import __version__, evaluate, history, llm
from whtune.cases import BAD_PROPOSALS
from whtune.replay import Rejected, verify
from whtune.tuner import tune

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="warehouse-size-tuner", version=__version__)
_con = history.build()
_audit: list[dict] = []
_runs: dict[str, dict] = {}
_eval: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__,
            "warehouses": len(history.warehouses(_con)), "gateway": llm.configured()}


@app.get("/api/warehouses")
def warehouses() -> list[dict]:
    return [{**w, **history.profile(_con, w["name"]), "profile_sql": history.PROFILE_SQL}
            for w in history.warehouses(_con)]


class TuneReq(BaseModel):
    warehouse: str
    use_model: bool = False


@app.post("/api/tune")
def run_tune(req: TuneReq, request: Request) -> dict:
    if not history.warehouse(_con, req.warehouse):
        raise HTTPException(404, f"unknown warehouse {req.warehouse!r}")
    out = tune(_con, req.warehouse, req.use_model, _visitor(request))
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
    wh = history.warehouse(_con, bad["warehouse"])
    try:
        verify(history.queries(_con, wh["name"]), wh, bad["proposal"])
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
    res = run[run["chosen"]]["result"]
    entry = {"at": time.strftime("%H:%M:%S", time.gmtime()),
             "warehouse": run["warehouse"]["name"], "decision": run["decision"],
             "setting": f"{res['proposed']['size']} / {res['proposed']['auto_suspend']}s",
             "saving_pct": res["saving_pct"], "simulated": True}
    _audit.append(entry)
    return entry


@app.get("/api/audit")
def audit() -> list[dict]:
    return _audit[-50:]


@app.get("/api/eval")
def get_eval() -> dict:
    if not _eval:
        _eval.update(evaluate.run(_con))
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
