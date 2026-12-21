from __future__ import annotations

import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, explain, llm, model, render
from .evaluate import run as run_eval

app = FastAPI(title="terraform-modules-state-org-planner", version="0.1.0")
STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 300
_sessions: OrderedDict[str, dict[str, Any]] = OrderedDict()
_eval_cache: dict[str, Any] = {}


def _session(sid: str) -> dict[str, Any]:
    s = _sessions.get(sid)
    if s is None:
        s = _sessions[sid] = {"approved": [], "audit": []}
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return s


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class State(BaseModel):
    applied: list[str] = Field(default_factory=list, max_length=40)
    service: str = Field(default="telemetry-ingest", max_length=40)
    environments: list[str] = Field(default_factory=lambda: ["dev", "staging", "prod"], max_length=3)
    region: str = Field(default="us-east-2", max_length=20)
    data_class: str = Field(default="regulated", max_length=20)
    needs_vpc: bool = True
    extra_services: int = Field(default=0, ge=0, le=5)


class ChangeReq(State):
    change: str = Field(max_length=120)
    session: str = Field(default="anon", max_length=64)
    use_llm: bool = False


def _cfg(req: State) -> dict[str, Any]:
    try:
        cfg = data.seed({
            "service": req.service,
            "environments": req.environments,
            "region": req.region,
            "data_class": req.data_class,
            "needs_vpc": req.needs_vpc,
            "extra_services": req.extra_services,
        })
    except data.ConfigError as e:
        raise HTTPException(400, str(e)) from None
    try:
        for ch in req.applied:
            cfg = data.apply(cfg, ch)
    except KeyError:
        raise HTTPException(400, "unknown change in applied list") from None
    return cfg


def _find(cfg: dict[str, Any], change: str) -> dict[str, Any]:
    try:
        return model.find(cfg, change)
    except KeyError:
        raise HTTPException(404, "that change is not currently proposed") from None


def _audit(s: dict[str, Any], action: str, change: str, detail: str) -> dict[str, Any]:
    e = {"n": len(s["audit"]) + 1, "at": time.strftime("%H:%M:%S", time.gmtime()), "action": action,
         "change": change, "detail": detail}
    s["audit"].append(e)
    return e


def _why(blast: dict[str, Any]) -> str:
    return "; ".join(c["detail"] for c in blast["checks"] if not c["ok"])


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.post("/api/state")
def state(req: State) -> dict[str, Any]:
    return {"summary": model.summary(_cfg(req)), "applied": req.applied}


@app.post("/api/plan")
def plan(req: State) -> dict[str, Any]:
    cfg = _cfg(req)
    return {"summary": model.summary(cfg), "org": model.org(cfg), "state": model.state(cfg),
            "scale": model.scale(cfg), "findings": model.findings(cfg), "applied": req.applied}


@app.post("/api/render")
def render_ep(req: State) -> dict[str, Any]:
    return {"files": render.render(_cfg(req)), "applied": req.applied}


@app.post("/api/explain")
def explain_ep(req: ChangeReq, request: Request) -> dict[str, Any]:
    rec = _find(_cfg(req), req.change)
    return explain.explain(rec, req.use_llm, _visitor(request))


@app.post("/api/approve")
def approve(req: ChangeReq) -> dict[str, Any]:
    rec = _find(_cfg(req), req.change)
    s = _session(req.session)
    if rec["blast"]["blocked"]:
        _audit(s, "refused", req.change, _why(rec["blast"]))
        raise HTTPException(422, f"blocked by blast-radius check: {_why(rec['blast'])}")
    if req.change not in s["approved"]:
        s["approved"].append(req.change)
    return {"approved": True, "audit": _audit(s, "approved", req.change, "approved by reviewer")}


@app.post("/api/apply")
def apply(req: ChangeReq) -> dict[str, Any]:
    cfg = _cfg(req)
    s = _session(req.session)
    if req.change not in s["approved"]:
        _audit(s, "refused", req.change, "apply attempted without approval")
        raise HTTPException(409, "approval required before apply")
    rec = _find(cfg, req.change)
    s["approved"].remove(req.change)
    if rec["blast"]["blocked"]:
        _audit(s, "refused", req.change, _why(rec["blast"]))
        raise HTTPException(422, f"blocked by blast-radius check: {_why(rec['blast'])}")
    after_cfg = data.apply(cfg, req.change)
    b, a = model.metrics(cfg), model.metrics(after_cfg)
    entry = _audit(s, "applied (simulated)", req.change, f"{rec['title']}: {_delta(b, a)}")
    return {"applied": [*req.applied, req.change], "before": b, "after": a, "audit": entry,
            "summary": model.summary(after_cfg)}


def _delta(b: dict[str, Any], a: dict[str, Any]) -> str:
    return ", ".join(f"{k} {b[k]} to {a[k]}" for k in b if b[k] != a[k]) or "no metric change"


@app.get("/api/audit")
def audit(session: str = "anon") -> dict[str, Any]:
    return {"audit": _session(session)["audit"]}


@app.post("/api/evidence")
def evidence(req: State) -> dict[str, Any]:
    return {"controls": model.evidence(_cfg(req)), "applied": req.applied}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    if "r" not in _eval_cache:
        _eval_cache["r"] = run_eval()
    return _eval_cache["r"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
