from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .data import SAMPLES, SCENARIOS
from .diagnose import diagnose, narrate, validate_log
from .engine import POLICIES, query, run_call
from .evaluate import run as run_eval
from .extract import extract
from .flow import FEATURES, build_flow, lint, normalise_features, validate_shape

app = FastAPI(title="ivr-crm-payment-flow-simulator", version="0.1.0")
STATIC = Path(__file__).parent / "static"
RUNS: OrderedDict[str, dict[str, Any]] = OrderedDict()
COUNTER = [0]


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class DesignReq(BaseModel):
    requirements: str = Field(max_length=1200)
    use_llm: bool = False


class LintReq(BaseModel):
    flow: dict[str, Any]


class RunReq(BaseModel):
    scenario: str = "healthy"
    policy: str = "hardened"
    local_time: str = Field("14:05", pattern=r"^\d\d:\d\d$")
    flow: dict[str, Any] | None = None


class DiagReq(BaseModel):
    run_id: str | None = None
    events: list[dict[str, Any]] | None = None
    charges: list[dict[str, Any]] | None = None
    use_llm: bool = False


class QueryReq(BaseModel):
    run_id: str
    sql: str = Field(max_length=600)


def _flow(raw: dict[str, Any] | None) -> dict[str, Any]:
    flow = raw or build_flow(FEATURES)
    try:
        validate_shape(flow)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return flow


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/samples")
def samples() -> dict[str, Any]:
    return {"requirements": SAMPLES, "scenarios": SCENARIOS, "policies": POLICIES, "features": FEATURES}


@app.post("/api/design")
def design(req: DesignReq, request: Request) -> dict[str, Any]:
    try:
        ex = extract(req.requirements, _visitor(request), req.use_llm)
    except llm.LimitReached:
        ex = {**extract(req.requirements), "source": "keyword rules (free model limit reached)"}
    feats = normalise_features(ex["features"])
    flow = build_flow(feats)
    return {**ex, "features": feats, "flow": flow, "lint": lint(flow)}


@app.post("/api/lint")
def lint_ep(req: LintReq) -> dict[str, Any]:
    try:
        return {"findings": lint(req.flow)}
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/run")
def run(req: RunReq) -> dict[str, Any]:
    flow = _flow(req.flow)
    try:
        res = run_call(flow, req.scenario, req.policy, req.local_time)
    except KeyError as e:
        raise HTTPException(404, f"unknown {e.args[0]}") from None
    COUNTER[0] += 1
    rid = f"call_{COUNTER[0]:04d}"
    RUNS[rid] = res
    while len(RUNS) > 60:
        RUNS.popitem(last=False)
    return {"run_id": rid, **res}


@app.get("/api/matrix")
def matrix() -> list[dict[str, Any]]:
    flow = build_flow(FEATURES)
    rows = []
    for sc, blurb in SCENARIOS.items():
        row: dict[str, Any] = {"scenario": sc, "blurb": blurb}
        for pol in POLICIES:
            r = run_call(flow, sc, pol)
            row[pol] = {"outcome": r["outcome"], "label": r["verdict"]["label"], "problems": r["verdict"]["problems"],
                        "charges": len(r["charges"])}
        rows.append(row)
    return rows


@app.post("/api/diagnose")
def diagnose_ep(req: DiagReq, request: Request) -> dict[str, Any]:
    if req.events is not None:
        try:
            events, charges = validate_log(req.events, req.charges)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
    elif req.run_id:
        if req.run_id not in RUNS:
            raise HTTPException(404, "call expired; place the call again")
        events, charges = RUNS[req.run_id]["events"], RUNS[req.run_id]["charges"]
    else:
        raise HTTPException(422, "give a run_id or events")
    res = diagnose(events, charges)
    try:
        note = narrate(res, _visitor(request)) if req.use_llm else {
            "text": " ".join(f"{f['meaning']} {f['fix']}" for f in res["findings"][:2]) or res["summary"], "source": llm.source_label(None)}
    except llm.LimitReached:
        note = {"text": res["summary"], "source": "offline rules (free model limit reached)"}
    return {**res, "explain": note}


@app.post("/api/query")
def query_ep(req: QueryReq) -> dict[str, Any]:
    if req.run_id not in RUNS:
        raise HTTPException(404, "call expired; place the call again")
    try:
        return query(RUNS[req.run_id], req.sql)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
