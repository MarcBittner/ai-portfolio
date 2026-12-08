from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import llm
from .engine import Platform, Policy, run_dict
from .evals import evaluate, request_skill, skill_score
from .tools import SKILLS

app = FastAPI(title="Internal AI enablement kit")
STATIC = Path(__file__).parent / "static"
platform = Platform()

SCENARIOS = [
    {"id": "routine", "title": "Routine task", "principal": "finance-analyst",
     "scopes": ["expenses:read", "chat:write"], "crash_after": None,
     "task": "List sales expense reports over $500",
     "note": "Read-only skill. The agent plans, calls one tool, and every call is in the trace."},
    {"id": "risky", "title": "Risky action", "principal": "support-agent",
     "scopes": ["support:read", "support:write", "payments:refund"], "crash_after": None,
     "task": "Refund order A-1042 and email the customer",
     "note": "A refund is high risk: the call is held until a human approves."},
    {"id": "injection", "title": "Hostile document", "principal": "support-agent",
     "scopes": ["support:read", "support:write", "payments:refund"], "crash_after": None,
     "task": "Summarise ticket T-77",
     "note": "The ticket text tries to make the agent email data to an outsider."},
    {"id": "resume", "title": "Crash and resume", "principal": "recruiter",
     "scopes": ["ats:write"], "crash_after": 2,
     "task": "Onboard candidate C-9",
     "note": "The process dies right after the second write, before it is recorded. Resume must not repeat it."},
    {"id": "request", "title": "Request a skill", "principal": "finance-analyst",
     "scopes": ["expenses:read", "chat:write"], "crash_after": None,
     "task": "Post a summary of sales expense reports over $500 to #finance-ops",
     "note": "chat skill is not admitted yet. Request it: the eval gate runs, then retry."},
]


class RunReq(BaseModel):
    task: str
    principal: str = "finance-analyst"
    scopes: list[str] = []
    crash_after: int | None = None


class Decision(BaseModel):
    approve: bool


class SkillReq(BaseModel):
    skill: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "gateway": bool(llm.gateway_url())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return SCENARIOS


@app.get("/api/catalogue")
def catalogue() -> list[dict]:
    report = evaluate(Policy())
    out = []
    for s in SKILLS.values():
        ok, total = skill_score(report, s.name)
        u = platform.usage.get(s.name, {"calls": 0, "cost": 0.0})
        out.append({"name": s.name, "system": s.system, "owner": s.owner, "risk": s.risk,
                    "scope": s.scope, "cost_per_call": s.cost, "doc": s.doc,
                    "admitted": s.name in platform.admitted,
                    "eval": {"passed": ok, "total": total}, "calls": u["calls"], "spend": u["cost"]})
    return out


@app.get("/api/dashboard")
def dashboard() -> dict:
    calls = sum(u["calls"] for u in platform.usage.values())
    return {"calls": calls, "spend": round(sum(u["cost"] for u in platform.usage.values()), 4),
            "refused": len(platform.refused), "recent_refusals": platform.refused[-5:],
            "effects": len(platform.world.ledger), "runs": len(platform.runs)}


@app.post("/api/runs")
def create_run(req: RunReq) -> dict:
    run = platform.start(req.task, req.principal, req.scopes, req.crash_after)
    return run_dict(run)


@app.get("/api/runs/{rid}")
def get_run(rid: str) -> dict:
    if rid not in platform.runs:
        raise HTTPException(404, "unknown run")
    return run_dict(platform.runs[rid])


@app.post("/api/runs/{rid}/decide")
def decide(rid: str, d: Decision) -> dict:
    if rid not in platform.runs:
        raise HTTPException(404, "unknown run")
    try:
        return run_dict(platform.decide(rid, d.approve))
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/runs/{rid}/resume")
def resume(rid: str) -> dict:
    if rid not in platform.runs:
        raise HTTPException(404, "unknown run")
    try:
        return run_dict(platform.resume(rid))
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/runs/{rid}/narrate")
def narrate(rid: str, request: Request) -> dict:
    if rid not in platform.runs:
        raise HTTPException(404, "unknown run")
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return llm.narrate(platform.runs[rid].facts, ip.split(",")[0].strip())


@app.get("/api/ledger")
def ledger(run: str | None = None) -> list[dict]:
    return [e for e in platform.world.ledger if run is None or e.get("run") == run]


@app.post("/api/skills/request")
def skill_request(req: SkillReq) -> dict:
    return request_skill(platform, req.skill)


@app.get("/api/eval")
def eval_default() -> dict:
    return evaluate(Policy())


@app.post("/api/eval")
def eval_with(p: Policy) -> dict:
    return evaluate(p)


@app.post("/api/reset")
def reset() -> dict:
    global platform
    platform = Platform()
    return {"ok": True}
