from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from nodeplan import llm
from nodeplan.plan import patch, review, summary_facts
from nodeplan.sim import parse

HERE = Path(__file__).parent
SCENARIOS = {"evening-peak": "Evening peak", "spot-savings": "Spot savings gone wrong", "healthy": "Healthy cluster"}

app = FastAPI(title="node-pool-autoscaling-planner")


class Doc(BaseModel):
    yaml: str = Field(max_length=100_000)


class Approval(Doc):
    approver: str = Field(max_length=80)
    plan_hash: str


def _review(text: str) -> dict:
    try:
        return review(parse(text))
    except Exception as exc:
        raise HTTPException(422, str(exc)[:600]) from exc


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return [{"id": k, "title": v, "yaml": (HERE / "scenarios" / f"{k}.yaml").read_text()} for k, v in SCENARIOS.items()]


@app.post("/api/analyze")
def analyze(doc: Doc):
    return _review(doc.yaml)


@app.post("/api/explain")
def explain(doc: Doc, request: Request):
    facts, template = summary_facts(_review(doc.yaml))
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return llm.explain(facts, template, visitor, max_tokens=90)


@app.post("/api/approve")
def approve(a: Approval):
    rev = _review(a.yaml)
    if not a.approver.strip():
        raise HTTPException(409, "an approver name is required")
    if a.plan_hash != rev["plan_hash"]:
        raise HTTPException(409, "the plan changed since it was reviewed: analyze again")
    if not rev["changes"]:
        raise HTTPException(409, "there is nothing to approve")
    return {"approved_by": a.approver.strip(), "plan_hash": rev["plan_hash"], "patch": patch(rev), "note": "simulated: no cluster is touched"}
