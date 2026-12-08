import collections
import os
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate as ev
from . import llmclf, store
from .classifiers import DESCRIPTIONS, PRESETS, classify, retrieve
from .rulebook import LABEL_TEXT, RULES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="eligibility-classifier-lab", docs_url="/api/docs", openapi_url="/api/openapi.json")
_HITS: dict[str, collections.deque] = collections.defaultdict(collections.deque)
LLM_PER_10MIN = int(os.environ.get("LLM_PER_10MIN", "30"))


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (req.client.host if req.client else "")) or "anon"


def _limit(req: Request, cost: int = 1) -> None:
    q, now = _HITS[_visitor(req)], time.time()
    while q and now - q[0] > 600:
        q.popleft()
    if len(q) + cost > LLM_PER_10MIN:
        raise HTTPException(429, "model calls are limited per visitor; try again in a few minutes")
    q.extend([now] * cost)


class RunReq(BaseModel):
    candidate: str = Field(max_length=40)
    overrides: dict[str, bool | float] | None = None


class TextReq(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=300)
    candidate: str = Field(default="retrieval-v2", max_length=40)


class CaseReq(BaseModel):
    run_id: int
    case_id: str = Field(max_length=10)
    cluster: str = Field(default="manual", max_length=80)


def _cfg(name: str, overrides: dict | None = None):
    if name not in PRESETS:
        raise HTTPException(404, f"unknown candidate {name!r}")
    return ev.config_for(name, overrides)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "cases": len(store.all_cases())}


@app.get("/api/meta")
def meta() -> dict:
    cases = store.all_cases()
    return {
        "candidates": [{"name": n, "params": c.params(), "about": DESCRIPTIONS[n],
                        "production": n == ev.PRODUCTION} for n, c in PRESETS.items()],
        "policy": ev.POLICY, "labels": LABEL_TEXT, "slices": list(ev.SLICES),
        "rules": [{"id": r.id, "name": r.name, "label": r.label, "text": r.text} for r in RULES],
        "label_quality": ev.label_quality(cases),
        "n_cases": len(cases), "n_regression": sum(c.slice == "regression" for c in cases),
        "gateway": bool(llmclf.gateway_url()),
    }


@app.post("/api/run")
def run(req: RunReq) -> dict:
    cfg = _cfg(req.candidate, req.overrides)
    cases = store.all_cases()
    report = ev.run(cases, cfg)
    prod = ev.run(cases, PRESETS[ev.PRODUCTION])
    g = ev.gate(report, prod, ev.label_quality(cases))
    rid = store.save_run(report, g["passed"])
    return {"run_id": rid, "report": report, "production": {k: prod[k] for k in
            ("candidate", "accuracy", "macro_f1", "slices", "false_eligible")},
            "gate": g, "clusters": ev.clusters(cases, report)}


@app.get("/api/runs")
def runs() -> list[dict]:
    return store.list_runs()


@app.get("/api/runs/{run_id}/case/{case_id}")
def run_case(run_id: int, case_id: str) -> dict:
    report = store.get_run(run_id)
    if report is None:
        raise HTTPException(404, "unknown run")
    case = next((c for c in store.all_cases() if c.id == case_id), None)
    row = next((r for r in report["cases"] if r["id"] == case_id), None)
    if case is None or row is None:
        raise HTTPException(404, "unknown case")
    return {"case": case.__dict__, "row": row, "judge": ev.judge(case, row),
            "retrieved": [{"rule": r, "cosine": round(s, 3)}
                          for r, s in retrieve(case.title, case.description, 3)]}


@app.post("/api/regression")
def regression(req: CaseReq) -> dict:
    case = next((c for c in store.all_cases() if c.id == req.case_id), None)
    if case is None:
        raise HTTPException(404, "unknown case")
    if case.source != "base":
        return {"case_id": case.id, "created": False, "n_regression": len(store.regression_cases())}
    src = case
    new, created = store.add_regression(src, req.cluster)
    return {"case_id": new.id, "created": created, "n_regression": len(store.regression_cases())}


@app.post("/api/classify")
def classify_one(req: TextReq) -> dict:
    cfg = _cfg(req.candidate)
    p = classify(req.title, req.description, cfg)
    return {"candidate": cfg.name, "label": p.label, "rule": p.rule, "trace": p.trace,
            "retrieved": [{"rule": r, "cosine": round(s, 3)} for r, s in
                          retrieve(req.title, req.description, 3)]}


@app.post("/api/llm/classify")
def llm_classify(req: TextReq, request: Request) -> dict:
    _limit(request)
    out = llmclf.classify_text(req.title, req.description, _visitor(request))
    out["trusted"] = bool(llmclf.CALIBRATION.snapshot().get("passed"))
    return out


@app.post("/api/llm/calibrate")
def calibrate(request: Request) -> dict:
    snap = llmclf.CALIBRATION.snapshot()
    if snap["status"] != "running":
        _limit(request, len(llmclf.CALIBRATION_IDS))
        llmclf.CALIBRATION.start(_visitor(request))
    return llmclf.CALIBRATION.snapshot()


@app.get("/api/llm/calibrate")
def calibrate_status() -> dict:
    return llmclf.CALIBRATION.snapshot()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
