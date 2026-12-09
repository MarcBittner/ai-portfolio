import hashlib
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from qsop import evaluate, gateway, planner, review
from qsop.drills import DRILLS
from qsop.gate import check
from qsop.resource import view

app = FastAPI(title="quorum-safe-storage-operator")
STATIC = Path(__file__).parent / "static"
AUDIT: list[dict] = []


class Plan(BaseModel):
    drill: str
    steps: list[str] = Field(max_length=14)


class Apply(Plan):
    approver: str = Field(default="", max_length=60)


def drill(drill_id: str):
    if drill_id not in DRILLS:
        raise HTTPException(404, "unknown drill")
    return DRILLS[drill_id]


def visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0]


@app.get("/health")
def health():
    return {"ok": True, "gateway": gateway.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/drills")
def drills():
    return [{"id": d.id, "title": d.title, "story": d.story, "tempting": list(d.tempting), "state": view(d.state)}
            for d in DRILLS.values()]


@app.post("/api/check")
def check_plan(plan: Plan):
    result = check(drill(plan.drill).state, plan.steps)
    result["state"] = view(result["state"])
    return result


@app.post("/api/propose/{drill_id}")
def propose(drill_id: str, request: Request):
    return planner.propose(drill(drill_id), visitor(request))


@app.post("/api/apply")
def apply_plan(body: Apply):
    """Re-checks the plan at apply time; a refused plan never runs, approved or not."""
    if not body.approver.strip():
        raise HTTPException(403, "a named person must approve before the operator acts")
    result = check(drill(body.drill).state, body.steps)
    if not result["safe"]:
        refused = next((r for r in result["rows"] if not r["ok"]), None)
        raise HTTPException(409, f"gate refused: {refused['step']}: {refused['why']}" if refused else "empty plan")
    prev = AUDIT[-1]["hash"] if AUDIT else "genesis"
    entry = {"drill": body.drill, "steps": body.steps, "approver": body.approver.strip(),
             "recovered": result["recovered"], "prev": prev}
    entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:16]
    AUDIT.append(entry)
    del AUDIT[:-200]
    return {"rows": result["rows"], "state": view(result["state"]), "recovered": result["recovered"], "audit": entry}


@app.get("/api/review/{name}")
def rule(name: str):
    if name not in review.POLICIES:
        raise HTTPException(404, "unknown rule")
    return review.review(name)


@app.post("/api/review/{name}/model")
def rule_model(name: str, request: Request):
    r = rule(name)
    return planner.model_review(r["source"], r["verdict"], visitor(request))


@app.get("/api/eval")
def eval_report():
    return evaluate.report()
