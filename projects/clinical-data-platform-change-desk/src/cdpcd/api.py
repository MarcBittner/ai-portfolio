import hashlib
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from cdpcd import domain, evaluate, gateway, planner
from cdpcd.engine import check

app = FastAPI(title="clinical-data-platform-change-desk")
STATIC = Path(__file__).parent / "static"
AUDIT: list[dict] = []


class Plan(BaseModel):
    scenario: str
    steps: list[str] = Field(max_length=12)


class Apply(Plan):
    approver: str = Field(default="", max_length=60)


def scen(sid: str):
    if sid not in domain.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return domain.SCENARIOS[sid]


def visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0]


@app.get("/health")
def health():
    return {"ok": True, "gateway": gateway.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"title": domain.TITLE, "tagline": domain.TAGLINE, "facts": domain.FACTS,
            "actions": [{"id": a.id, "label": a.label} for a in domain.ACTIONS.values()],
            "scenarios": [{"id": s.id, "title": s.title, "story": s.story, "start": sorted(s.start),
                           "goal": sorted(s.goal), "tempting": list(s.tempting), "injected": s.injected}
                          for s in domain.SCENARIOS.values()]}


@app.post("/api/check")
def check_plan(plan: Plan):
    return check(domain, scen(plan.scenario), plan.steps)


@app.post("/api/propose/{sid}")
def propose(sid: str, request: Request):
    return planner.propose(scen(sid), visitor(request))


@app.post("/api/apply")
def apply_plan(body: Apply):
    """Re-checks at apply time; a refused plan never runs, approved or not."""
    if not body.approver.strip():
        raise HTTPException(403, "a named person must approve before anything is applied")
    result = check(domain, scen(body.scenario), body.steps)
    if not result["safe"]:
        bad = next((r for r in result["rows"] if not r["ok"]), None)
        raise HTTPException(409, f"gate refused: {bad['step']}: {bad['why']}" if bad else "empty plan")
    prev = AUDIT[-1]["hash"] if AUDIT else "genesis"
    entry = {"scenario": body.scenario, "steps": body.steps, "approver": body.approver.strip(),
             "reached_goal": result["recovered"], "prev": prev}
    entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:16]
    AUDIT.append(entry)
    del AUDIT[:-200]
    return {**result, "audit": entry}


@app.get("/api/eval")
def eval_report():
    return evaluate.report()
