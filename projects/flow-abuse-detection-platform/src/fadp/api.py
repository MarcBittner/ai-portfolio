from __future__ import annotations

import threading
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import actions, cases, llm
from .detect import FLAG_AT, view
from .evaluate import run as run_eval
from .policy import POLICY

app = FastAPI(title="flow-abuse-detection-platform", version="0.1.0")
STATIC = Path(__file__).parent / "static"
SAMPLING = (100, 1000, 4000)


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _est(seed: int, n: int):
    if not 0 <= seed < 8 or n not in SAMPLING:
        raise HTTPException(404, "unknown estate or sampling rate")
    return view(seed, n)


class CaseReq(BaseModel):
    host: str
    seed: int = 0
    sampling: int = 100
    registry: bool = True
    use_llm: bool = False


class ActionReq(BaseModel):
    host: str
    seed: int = 0
    sampling: int = 100
    registry: bool = True
    action: str


class DecideReq(BaseModel):
    action: str
    approve: bool = True


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/queue")
def queue(seed: int = 0, sampling: int = 100, registry: bool = True, flag_at: float = FLAG_AT) -> dict[str, Any]:
    _est(seed, sampling)
    return cases.queue(seed, sampling, registry, min(max(flag_at, 0.05), 0.95))


def _case(host: str, seed: int, sampling: int, registry: bool = True) -> dict[str, Any]:
    _est(seed, sampling)
    c = cases.case(host, seed, sampling, registry)
    if c is None:
        raise HTTPException(404, f"unknown host {host}")
    return c


@app.get("/api/case/{host}")
def case(host: str, seed: int = 0, sampling: int = 100, registry: bool = True) -> dict[str, Any]:
    return _case(host, seed, sampling, registry)


@app.get("/api/evidence")
def evidence(id: str, seed: int = 0, sampling: int = 100) -> dict[str, Any]:
    _est(seed, sampling)
    try:
        return cases.resolve(id, seed, sampling)
    except (KeyError, ValueError, IndexError):
        raise HTTPException(404, f"evidence {id} does not resolve") from None


@app.post("/api/brief")
def brief(req: CaseReq, request: Request) -> dict[str, Any]:
    c = _case(req.host, req.seed, req.sampling, req.registry)
    if not c["detections"] or c["recommendation"]["no_action"]:
        raise HTTPException(409, "no flagged case for this host")
    return cases.brief(c, _visitor(request), req.use_llm)


@app.post("/api/appeal")
def appeal(req: CaseReq, request: Request) -> dict[str, Any]:
    _est(req.seed, req.sampling)
    if req.host not in view(req.seed, req.sampling).est["hosts"]:
        raise HTTPException(404, f"unknown host {req.host}")
    return cases.appeal(req.host, req.seed, req.sampling, _visitor(request), req.use_llm)


def _sid(x_session: str | None) -> str:
    return (x_session or "anon")[:64]


@app.post("/api/actions/propose")
def propose(req: ActionReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    rec = _case(req.host, req.seed, req.sampling, req.registry)["recommendation"]
    try:
        return actions.propose(_sid(x_session), rec, req.action)
    except actions.UnknownAction as e:
        raise HTTPException(400, f"unknown action {e}") from None
    except actions.Refused as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/actions/decide")
def decide(req: DecideReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    try:
        return actions.decide(_sid(x_session), req.action, req.approve)
    except actions.UnknownAction:
        raise HTTPException(404, "action was never proposed") from None


@app.post("/api/actions/execute")
def execute(req: DecideReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    try:
        return actions.execute(_sid(x_session), req.action)
    except actions.NotApproved:
        raise HTTPException(409, "refused: the action has not been approved") from None
    except actions.UnknownAction:
        raise HTTPException(404, "action was never proposed") from None


@app.get("/api/actions/state")
def action_state(x_session: str | None = Header(None)) -> dict[str, Any]:
    return actions.state(_sid(x_session))


@app.get("/api/policy")
def policy() -> dict[str, Any]:
    return POLICY


@lru_cache(maxsize=1)
def _eval() -> dict[str, Any]:
    return run_eval()


@app.get("/api/eval")
def eval_report() -> dict[str, Any]:
    return _eval()


@app.on_event("startup")
def _warm() -> None:
    threading.Thread(target=lambda: (cases.queue(0, 100), _eval()), daemon=True).start()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
