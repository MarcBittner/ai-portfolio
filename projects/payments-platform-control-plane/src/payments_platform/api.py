from __future__ import annotations

import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import advise, data, diagnose, explain, goldenpath, llm, sim
from .evaluate import run as run_eval

app = FastAPI(title="payments-platform-control-plane", version="0.1.0")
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


class ChangeReq(State):
    change: str = Field(max_length=120)
    session: str = Field(default="anon", max_length=64)
    use_llm: bool = False


class BurstReq(State):
    multiplier: float | None = Field(default=None, ge=1, le=8)


class GoldenReq(BaseModel):
    service: str = Field(max_length=40)
    team: str = Field(max_length=30)
    rps: int = Field(default=400, ge=1, le=100_000)
    p99_ms: int = Field(default=80, ge=5, le=2000)
    engine: str = Field(default="terraform", max_length=20)
    features: list[str] = Field(default_factory=list, max_length=4)


class DiagnoseReq(BaseModel):
    sample: str | None = Field(default=None, max_length=40)
    logs: str = Field(default="", max_length=20_000)
    plan: str = Field(default="", max_length=20_000)
    use_llm: bool = False


def _env(applied: list[str]) -> dict[str, Any]:
    env = data.seed_env()
    try:
        for ch in applied:
            env = sim.apply_change(env, ch)
    except (KeyError, ValueError, IndexError, StopIteration):
        raise HTTPException(400, "unknown change in applied list") from None
    return env


def _find(env: dict[str, Any], change: str) -> dict[str, Any]:
    for f in advise.findings(env):
        if f["id"] == change:
            return f
        al = f.get("alternative")
        if al and al["id"] == change:
            return {**f, "id": change, "title": al["label"], "blast": al["blast"], "diff": al["diff"],
                    "after": al["after"], "rationale": f["rationale"] + " " + al["rationale"]}
    raise HTTPException(404, "that change is not currently proposed")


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
    return {"summary": sim.summary(_env(req.applied)), "applied": req.applied}


@app.post("/api/analyze")
def analyze(req: State) -> dict[str, Any]:
    env = _env(req.applied)
    return {"findings": advise.findings(env), "summary": sim.summary(env)}


@app.post("/api/explain")
def explain_ep(req: ChangeReq, request: Request) -> dict[str, Any]:
    return explain.explain(_find(_env(req.applied), req.change), req.use_llm, _visitor(request))


@app.post("/api/approve")
def approve(req: ChangeReq) -> dict[str, Any]:
    rec = _find(_env(req.applied), req.change)
    s = _session(req.session)
    if rec["blast"]["blocked"]:
        _audit(s, "refused", req.change, _why(rec["blast"]))
        raise HTTPException(422, f"blocked by blast-radius check: {_why(rec['blast'])}")
    if req.change not in s["approved"]:
        s["approved"].append(req.change)
    return {"approved": True, "audit": _audit(s, "approved", req.change, "approved by reviewer")}


@app.post("/api/apply")
def apply(req: ChangeReq) -> dict[str, Any]:
    env = _env(req.applied)
    s = _session(req.session)
    if req.change not in s["approved"]:
        _audit(s, "refused", req.change, "apply attempted without approval")
        raise HTTPException(409, "approval required before apply")
    rec = _find(env, req.change)
    s["approved"].remove(req.change)
    if rec["blast"]["blocked"]:
        _audit(s, "refused", req.change, _why(rec["blast"]))
        raise HTTPException(422, f"blocked by blast-radius check: {_why(rec['blast'])}")
    after_env = sim.apply_change(env, req.change)
    b, a = sim.metrics(env), sim.metrics(after_env)
    entry = _audit(s, "applied (simulated)", req.change, f"{rec['title']}: {_delta(b, a)}")
    return {"applied": [*req.applied, req.change], "before": b, "after": a, "audit": entry,
            "summary": sim.summary(after_env)}


def _delta(b: dict[str, Any], a: dict[str, Any]) -> str:
    return ", ".join(f"{k} {b[k]} to {a[k]}" for k in b if b[k] != a[k]) or "no metric change"


@app.get("/api/audit")
def audit(session: str = "anon") -> dict[str, Any]:
    return {"audit": _session(session)["audit"]}


@app.post("/api/burst")
def burst_ep(req: BurstReq) -> dict[str, Any]:
    env = _env(req.applied)
    return {"burst": sim.burst(env, req.multiplier), "summary": sim.summary(env)}


@app.post("/api/goldenpath")
def goldenpath_ep(req: GoldenReq) -> dict[str, Any]:
    try:
        return goldenpath.render(req.model_dump())
    except ValueError as err:
        raise HTTPException(400, str(err)) from None


@app.get("/api/samples")
def samples() -> dict[str, Any]:
    return {"samples": {k: {"title": v["title"], "logs": v["logs"], "plan": v["plan"]}
                        for k, v in diagnose.SAMPLES.items()}}


@app.post("/api/diagnose")
def diagnose_ep(req: DiagnoseReq, request: Request) -> dict[str, Any]:
    logs, plan = req.logs, req.plan
    if req.sample:
        smp = diagnose.SAMPLES.get(req.sample)
        if smp is None:
            raise HTTPException(404, "unknown incident sample")
        logs, plan = smp["logs"], smp["plan"]
    if not logs.strip() and not plan.strip():
        raise HTTPException(400, "give logs or pick a sample")
    d = diagnose.diagnose(logs, plan)
    return {**d, "explanation": explain.explain_diagnosis(d, req.use_llm, _visitor(request))}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    if "r" not in _eval_cache:
        _eval_cache["r"] = run_eval()
    return _eval_cache["r"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
