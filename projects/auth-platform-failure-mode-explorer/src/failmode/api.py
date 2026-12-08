from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import actions, agent, explain, failures, policy, sim, telemetry, topology
from .evaluate import run as run_eval

app = FastAPI(title="auth-platform-failure-mode-explorer", version="0.1.0")
STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 300
_sessions: OrderedDict[str, dict[str, Any]] = OrderedDict()
_eval: dict[str, Any] = {}


def _session(sid: str) -> dict[str, Any]:
    s = _sessions.get(sid)
    if s is None:
        s = _sessions[sid] = {"approved": set(), "applied": {}, "audit": []}
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return s


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _fail(key: str) -> dict[str, Any]:
    f = failures.FAILURES.get(key)
    if f is None:
        raise HTTPException(404, "unknown failure")
    return f


def _log(s: dict[str, Any], what: str, action: str) -> None:
    s["audit"].append({"n": len(s["audit"]) + 1, "action": action, "what": what})


class ExploreReq(BaseModel):
    failure: str = Field(max_length=40)
    applied: list[str] = Field(default_factory=list, max_length=4)
    use_llm: bool = False


class DiagnoseReq(BaseModel):
    incident: str = Field(max_length=40)
    seed: int = Field(default=0, ge=0, le=99)


class ActReq(BaseModel):
    failure: str = Field(max_length=40)
    action: str = Field(max_length=40)
    session: str = Field(default="anon", max_length=64)


class PolicyReq(BaseModel):
    agent: str = Field(max_length=40)
    action: str = Field(max_length=40)
    tenant: str = Field(max_length=20)
    degraded: bool = False


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "service": "auth-platform-failure-mode-explorer"}


@app.get("/api/topology")
def topo() -> dict[str, Any]:
    return {"nodes": topology.NODES, "edges": topology.EDGES, "tenants": topology.TENANTS,
            "flows": {k: {"label": v["label"], "weight": v["weight"]} for k, v in topology.FLOWS.items()},
            "budget_min": round(topology.BUDGET_MIN, 2), "slo_pct": topology.SLO_PCT}


@app.get("/api/failures")
def failure_list() -> list[dict[str, Any]]:
    return [{"key": k, "title": f["title"], "node": f["node"], "summary": f["summary"],
             "mitigations": f["mitigations"]} for k, f in failures.FAILURES.items()]


@app.post("/api/explore")
def explore(req: ExploreReq, request: Request) -> dict[str, Any]:
    _fail(req.failure)
    f, mits = failures.resolve(req.failure, req.applied)
    before, now = sim.simulate(f), sim.simulate(f, mits)
    recs = agent.recommend(req.failure, before)
    best = next((r for r in recs if r["mutating"]), None)
    return {"failure": req.failure, "title": f["title"], "node": f["node"], "summary": f["summary"],
            "before": before, "now": now, "applied": req.applied, "recommendations": recs,
            "note": explain.summarize(f["title"], before, best, req.use_llm, _visitor(request))}


@app.get("/api/incidents")
def incidents() -> list[dict[str, Any]]:
    return [{"key": k, "title": telemetry.TITLES[k], "guided": k in telemetry.GUIDED} for k in telemetry.KEYS]


@app.post("/api/diagnose")
def diagnose(req: DiagnoseReq) -> dict[str, Any]:
    if req.incident not in telemetry.KEYS:
        raise HTTPException(404, "unknown incident")
    return agent.investigate(req.incident, req.seed)


@app.get("/api/incidents/{key}/evidence/{eid}")
def evidence(key: str, eid: str, seed: int = 0) -> dict[str, Any]:
    if key not in telemetry.KEYS:
        raise HTTPException(404, "unknown incident")
    for e in agent.investigate(key, seed)["evidence"]:
        if e["id"] == eid:
            return e
    raise HTTPException(404, "no such evidence")


@app.post("/api/actions/propose")
def propose(req: ActReq) -> dict[str, Any]:
    _fail(req.failure)
    p = actions.propose(req.failure, req.action)
    s = _session(req.session)
    _log(s, p["title"] + (" (blocked by a pre-check)" if p["blocked"] else ""), "proposed")
    return {**p, "approved": (req.failure, req.action) in s["approved"]}


@app.post("/api/actions/approve")
def approve(req: ActReq) -> dict[str, Any]:
    _fail(req.failure)
    p = actions.propose(req.failure, req.action)
    s = _session(req.session)
    if p["blocked"]:
        bad = next(c["text"] for c in p["checks"] if not c["ok"])
        _log(s, f"approve {req.action}: {bad}", "refused")
        raise HTTPException(422, f"blocked by a pre-check: {bad}")
    s["approved"].add((req.failure, req.action))
    _log(s, p["title"], "approved")
    return {"approved": True, "audit": s["audit"]}


@app.post("/api/actions/execute")
def execute(req: ActReq) -> dict[str, Any]:
    _fail(req.failure)
    s = _session(req.session)
    if req.action not in failures.MITIGATIONS or (req.failure, req.action) not in s["approved"]:
        _log(s, f"execute {req.action}: no recorded approval", "refused")
        raise HTTPException(409, "mutating action needs a recorded approval")
    r = actions.execute(req.failure, req.action)
    s["approved"].discard((req.failure, req.action))
    _log(s, f"{failures.MITIGATIONS[req.action]['title']}: failed requests "
            f"{r['before']['failed_pct']}% to {r['after']['failed_pct']}%, budget burn "
            f"{r['before']['budget_burn_pct']}% to {r['after']['budget_burn_pct']}%", "executed (simulated)")
    return {**r, "audit": s["audit"]}


@app.get("/api/audit")
def audit(session: str = "anon") -> dict[str, Any]:
    return {"audit": _session(session)["audit"]}


@app.get("/api/policy")
def policy_info() -> dict[str, Any]:
    return {"agents": policy.AGENTS, "risk": policy.RISK, "samples": policy.SAMPLES}


@app.post("/api/policy/check")
def policy_check(req: PolicyReq) -> dict[str, Any]:
    return policy.check(req.agent, req.action, req.tenant, req.degraded)


@app.get("/api/eval")
def eval_report() -> dict[str, Any]:
    if not _eval:
        _eval.update(run_eval())
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
