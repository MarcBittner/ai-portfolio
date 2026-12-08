from __future__ import annotations

import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import advise, data, explain, llm, sim
from .evaluate import run as run_eval

app = FastAPI(title="training-storage-advisor", version="0.1.0")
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


class RetentionReq(BaseModel):
    checkpoint: str
    keep_last: int = Field(default=3, ge=0, le=500)
    keep_every: int = Field(default=0, ge=0, le=500)
    keep_final: bool = True
    all: bool = False


class DatasetReq(BaseModel):
    size_tb: float = Field(gt=0, le=2000)
    tier: str = "ceph"
    avg_file_kb: float = Field(gt=0, le=10_000_000)
    last_access_days: float = Field(ge=0, le=5000)
    demand_gbps: float = Field(ge=0, le=500)
    gpus: int = Field(default=64, ge=0, le=20000)


def _env(applied: list[str]) -> dict[str, Any]:
    try:
        return sim.replay(data.seed_env(), applied)
    except (KeyError, ValueError, IndexError, StopIteration):
        raise HTTPException(400, "unknown change in applied list") from None


def _find(env: dict[str, Any], change: str) -> dict[str, Any]:
    for f in advise.findings(env):
        if f["id"] == change:
            return f
        if f.get("alternative", {}).get("id") == change:
            al = f["alternative"]
            return {**f, "id": change, "title": al["label"], "blast": al["blast"], "diff": al["diff"],
                    "after": al["after"], "rationale": f["rationale"] + " " + al["rationale"]}
    raise HTTPException(404, "that change is not currently proposed")


def _audit(s: dict[str, Any], action: str, change: str, detail: str) -> dict[str, Any]:
    e = {"n": len(s["audit"]) + 1, "at": time.strftime("%H:%M:%S", time.gmtime()), "action": action,
         "change": change, "detail": detail}
    s["audit"].append(e)
    return e


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.post("/api/state")
def state(req: State) -> dict[str, Any]:
    env = _env(req.applied)
    return {"summary": sim.summary(env), "policy": env["policy"], "applied": req.applied}


@app.post("/api/analyze")
def analyze(req: State) -> dict[str, Any]:
    env = _env(req.applied)
    return {"findings": advise.findings(env), "summary": sim.summary(env)}


@app.post("/api/explain")
def explain_ep(req: ChangeReq, request: Request) -> dict[str, Any]:
    rec = _find(_env(req.applied), req.change)
    return explain.explain(rec, req.use_llm, _visitor(request))


@app.post("/api/approve")
def approve(req: ChangeReq) -> dict[str, Any]:
    env = _env(req.applied)
    s = _session(req.session)
    rec = _find(env, req.change)
    if rec["blast"]["blocked"]:
        why = "; ".join(c["detail"] for c in rec["blast"]["checks"] if not c["ok"])
        _audit(s, "refused", req.change, why)
        raise HTTPException(422, f"blocked by blast-radius check: {why}")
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
    if rec["blast"]["blocked"]:
        s["approved"].remove(req.change)
        why = "; ".join(c["detail"] for c in rec["blast"]["checks"] if not c["ok"])
        _audit(s, "refused", req.change, why)
        raise HTTPException(422, f"blocked by blast-radius check: {why}")
    s["approved"].remove(req.change)
    after_env = sim.apply_change(env, req.change)
    b, a = advise.metrics(env), advise.metrics(after_env)
    entry = _audit(s, "applied (simulated)", req.change,
                   f"idle GPU ${b['idle_usd_day']:,.0f}->${a['idle_usd_day']:,.0f}/day, "
                   f"storage ${b['storage_usd_month']:,.0f}->${a['storage_usd_month']:,.0f}/month")
    return {"applied": [*req.applied, req.change], "before": b, "after": a, "audit": entry,
            "summary": sim.summary(after_env)}


@app.get("/api/audit")
def audit(session: str = "anon") -> dict[str, Any]:
    return {"audit": _session(session)["audit"]}


@app.post("/api/retention")
def retention(req: RetentionReq) -> dict[str, Any]:
    env = data.seed_env()
    c = next((x for x in env["checkpoints"] if x["id"] == req.checkpoint), None)
    if c is None:
        raise HTTPException(404, "unknown checkpoint stream")
    pol = None if req.all else {"keep_last": req.keep_last, "keep_every": req.keep_every,
                                "keep_final": req.keep_final}
    return {"stream": {k: c[k] for k in ("id", "size_tb", "interval_min", "run_hours", "tier")},
            "policy": pol, "result": sim.simulate_policy(env, c, pol),
            "recommended": sim.optimal_policy(c),
            "recommended_result": sim.simulate_policy(env, c, sim.optimal_policy(c))}


@app.post("/api/advise-dataset")
def advise_dataset(req: DatasetReq) -> dict[str, Any]:
    env = data.seed_env()
    if req.tier not in env["tiers"]:
        raise HTTPException(400, "tier must be vast, ceph or cold")
    env["datasets"], env["jobs"], env["checkpoints"] = [], [], []
    env["datasets"].append({"id": "your-dataset", "placement": {req.tier: req.size_tb},
                            "avg_file_kb": req.avg_file_kb, "last_access_days": req.last_access_days})
    if req.demand_gbps > 0 or req.gpus:
        env["jobs"].append({"id": "your-job", "gpus": req.gpus, "dataset": "your-dataset",
                            "demand_gbps": req.demand_gbps})
    mine = [f for f in advise.findings(env) if f["target"] == "your-dataset"]
    t = sim.throughput(env)["datasets"].get("your-dataset", {})
    return {"findings": mine, "stall": t.get("stall", 0.0), "limit": t.get("limit"),
            "monthly_usd": round(req.size_tb * env["tiers"][req.tier]["usd_tb_month"], 2)}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    if "r" not in _eval_cache:
        _eval_cache["r"] = run_eval()
    return _eval_cache["r"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
