from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import adserver as app_under_test
from . import attribute, evaluate, llm, slo, trial
from .investigate import investigate

STATIC = Path(__file__).parent / "static"
SAMPLE = 40
app = FastAPI(title="Ad request latency SLO board")


class Case(BaseModel):
    scenario: str


class Try(Case):
    fix: str


class Apply(Try):
    approver: str = Field(default="", max_length=60)


@lru_cache(maxsize=8)
def _case(key: str):
    sc = app_under_test.SCENARIOS[key]
    traces = [app_under_test.request(sc, i) for i in range(SAMPLE)]
    found = attribute.attribute(traces)
    worst = next(t for t in traces if t["trace_id"] == found["trace_id"])
    return sc, traces, found, worst


def case(key: str):
    if key not in app_under_test.SCENARIOS:
        raise HTTPException(404, "no such scenario")
    return _case(key)


def trial_for(body: Try) -> dict:
    sc, _, _, worst = case(body.scenario)
    if body.fix not in attribute.FIXES:
        raise HTTPException(422, "unknown fix")
    return trial.try_fix(sc, worst, body.fix)


@app.get("/health")
def health():
    return {"ok": True, "model_configured": llm.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return [{"key": s.key, "title": s.title, "blurb": s.blurb} for s in app_under_test.SCENARIOS.values()]


@app.post("/api/open")
def open_case(body: Case):
    sc, traces, found, worst = case(body.scenario)
    return {"slo": slo.evaluate(traces, sc.bad_minutes), "found": found, "trace": worst, "sample": SAMPLE,
            "load": {"rps": app_under_test.LOAD_RPS, "pods": app_under_test.PODS},
            "evidence": attribute.evidence(sc, worst, found), "fixes": [{"key": k, "text": v} for k, v in attribute.FIXES.items()]}


@app.post("/api/try")
def try_fix(body: Try):
    return trial_for(body)


@app.post("/api/apply")
def apply(body: Apply):
    result = trial_for(body)
    if not result["passed"]:
        return {"applied": False, "why": "This fix did not pass its trial, so it cannot be applied."}
    if not body.approver.strip():
        return {"applied": False, "why": "A named person has to approve the change."}
    return {"applied": True, "why": f"Approved by {body.approver.strip()}: {attribute.FIXES[body.fix]}. Rolled out pod by pod behind the burn-rate alert (simulated)."}


@app.post("/api/investigate")
def ask(body: Case, request: Request):
    _, _, found, worst = case(body.scenario)
    return investigate(worst, found, visitor=request.headers.get("x-forwarded-for", "").split(",")[0].strip())


@app.get("/api/eval")
def eval_report():
    return evaluate.run()


@app.get("/api/rules.yaml", response_class=PlainTextResponse)
def rules_yaml():
    return slo.rules_yaml()
