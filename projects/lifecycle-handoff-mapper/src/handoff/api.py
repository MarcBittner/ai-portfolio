"""Lifecycle handoff mapper: map People workflows, rank them, run cases, read new ones."""

import secrets
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import extract, rules, store
from .data import CASES, SENSITIVE, WORKFLOWS
from .runner import Run

app = FastAPI(title="Lifecycle handoff mapper")
RUNS: OrderedDict[str, Run] = OrderedDict()
STATIC = Path(__file__).parent / "static"


class Start(BaseModel):
    workflow: str
    case_id: str


class Decide(BaseModel):
    approve: bool


class Probe(BaseModel):
    field: str = Field(max_length=40)


class Text(BaseModel):
    text: str = Field(min_length=10, max_length=2000)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/workflows")
def workflows():
    out = []
    for key, w in WORKFLOWS.items():
        steps = []
        for s in w["steps"]:
            verdict, why = rules.classify(s)
            steps.append({**s, "verdict": verdict, "label": rules.LABELS[verdict], "why": why, "sensitive": sorted(SENSITIVE & set(s["reads"] + s["writes"]))})
        out.append({"key": key, "title": w["title"], "runs_per_month": w["runs_per_month"], "steps": steps, "gaps": rules.gaps(w["steps"]),
                    "cases": [{"id": c["id"], "label": c["label"]} for c in CASES[key]]})
    return out


@app.get("/api/ranking")
def ranking():
    return {"sql": store.RANKING_SQL, "rows": store.ranking()}


def _run(rid: str) -> Run:
    run = RUNS.get(rid)
    if not run:
        raise HTTPException(404, "That run has expired. Start the case again.")
    return run


@app.post("/api/runs")
def start(body: Start):
    if body.workflow not in CASES or body.case_id not in {c["id"] for c in CASES[body.workflow]}:
        raise HTTPException(422, "Unknown workflow or case.")
    rid = secrets.token_urlsafe(12)
    RUNS[rid] = Run(body.workflow, body.case_id)
    while len(RUNS) > 200:
        RUNS.popitem(last=False)
    return {"id": rid, **RUNS[rid].state()}


@app.post("/api/runs/{rid}/decide")
def decide(rid: str, body: Decide):
    run = _run(rid)
    run.decide(body.approve)
    return {"id": rid, **run.state()}


@app.post("/api/runs/{rid}/probe")
def probe(rid: str, body: Probe):
    run = _run(rid)
    if len(run.log) < 200:
        run.probe(body.field)
    return {"id": rid, **run.state()}


@app.post("/api/extract")
def read_process(body: Text):
    return extract.extract(body.text)
