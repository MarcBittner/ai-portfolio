from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, llm, store
from .candidates import BASELINE, CANDIDATES
from .data import SLICES
from .evaluate import review, run_eval
from .gate import MIN_KAPPA, RECALL_TOLERANCE, check_gate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="ai-document-review-rubric", version=__version__)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _candidate(name: str) -> str:
    if name not in CANDIDATES:
        raise HTTPException(404, f"unknown candidate {name}")
    return name


class ReviewIn(BaseModel):
    text: str = Field(min_length=20, max_length=20000)
    doc_type: str
    candidate: str = BASELINE


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "cases": len(store.all_cases())}


@app.get("/api/meta")
def meta() -> dict:
    return {"slices": SLICES, "baseline": BASELINE, "min_kappa": MIN_KAPPA,
            "recall_tolerance": RECALL_TOLERANCE,
            "candidates": [{"name": k, "description": v["description"]}
                           for k, v in CANDIDATES.items()]}


@app.get("/api/cases")
def cases() -> list[dict]:
    return [{k: c[k] for k in ("id", "slice", "defects", "verdict")} |
            {"title": c["text"].split("\n", 1)[0].lstrip("# "),
             "regression": c.get("regression", False)} for c in store.all_cases()]


@app.get("/api/cases/{case_id}")
def case(case_id: str, candidate: str = BASELINE) -> dict:
    found = next((c for c in store.all_cases() if c["id"] == case_id), None)
    if not found:
        raise HTTPException(404, "no such case")
    return {**found, "review": review(found["text"], found["slice"], _candidate(candidate))}


@app.post("/api/review")
def review_text(body: ReviewIn) -> dict:
    if body.doc_type not in SLICES:
        raise HTTPException(422, f"doc_type must be one of {', '.join(SLICES)}")
    return review(body.text, body.doc_type, _candidate(body.candidate))


@app.post("/api/feedback")
def feedback(body: ReviewIn, request: Request) -> dict:
    if body.doc_type not in SLICES:
        raise HTTPException(422, f"doc_type must be one of {', '.join(SLICES)}")
    out = review(body.text, body.doc_type, _candidate(body.candidate))
    return llm.feedback(out["findings"], _visitor(request))


@app.post("/api/run")
def run(candidate: str = BASELINE) -> dict:
    cases_ = store.all_cases()
    report = run_eval(_candidate(candidate), cases_)
    gate = check_gate(report, run_eval(BASELINE, cases_))
    store.record_run(candidate, report["overall"]["kappa"], gate["passed"])
    return {"report": report, "gate": gate, "clusters": store.clusters(report["failures"]),
            "runs": store.recent_runs()}


@app.post("/api/clusters/{key}/add")
def add_cluster(key: str, candidate: str = BASELINE) -> dict:
    report = run_eval(_candidate(candidate), store.all_cases())
    cluster = next((c for c in store.clusters(report["failures"]) if c["key"] == key), None)
    if not cluster:
        raise HTTPException(404, "no such cluster for this candidate")
    if cluster["added"]:
        raise HTTPException(409, "already added")
    return store.add_cluster_case(cluster)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
