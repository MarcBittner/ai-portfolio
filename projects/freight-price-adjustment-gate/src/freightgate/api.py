from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import model as cost_model
from .adjustments import BY_ID, CATALOG
from .experiment import Experiment
from .guardrails import check
from .pipeline import STAGES, Metrics, base_sample, run_events

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="freight-price-adjustment-gate")
MODEL = cost_model.fit()
SAMPLE = base_sample(MODEL)
METRICS = Metrics()
EXPERIMENTS: dict[str, Experiment] = {}
AUDIT: list[dict] = []


def _public(a) -> dict:
    return {"id": a.id, "source": a.source, "title": a.title, "delta": a.delta, "rationale": a.rationale,
            "checks": check(a, SAMPLE)}


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/model")
def model_info() -> dict:
    return {"features": cost_model.FEATURES, "coef": [round(c, 2) for c in MODEL.coef],
            "mape_pct": round(MODEL.mape * 100, 2)}


@app.get("/api/adjustments")
def adjustments() -> list[dict]:
    out = []
    for a in CATALOG:
        p = _public(a)
        p["gate"] = "pass" if all(c["ok"] for c in p["checks"]) else "blocked"
        out.append(p)
    return out


class RunReq(BaseModel):
    adjustment: str
    events: int = 300


@app.post("/api/run")
def run(req: RunReq) -> dict:
    adj = BY_ID.get(req.adjustment)
    if not adj:
        raise HTTPException(404, "unknown adjustment")
    pub = _public(adj)
    if not all(c["ok"] for c in pub["checks"]):
        raise HTTPException(422, {"blocked": [c for c in pub["checks"] if not c["ok"]]})
    exp = EXPERIMENTS.setdefault(adj.id, Experiment(adj.id))
    seed = 1000 + exp.arms["control"].n + exp.arms["treatment"].n
    stats = run_events(MODEL, adj, exp, METRICS, max(20, min(req.events, 1000)), seed)
    return {"adjustment": adj.id, "title": adj.title, "pipeline": stats, **exp.summary()}


class Decision(BaseModel):
    adjustment: str
    approve: bool


@app.post("/api/decide")
def decide(d: Decision) -> dict:
    exp = EXPERIMENTS.get(d.adjustment)
    if not exp:
        raise HTTPException(409, "no experiment yet")
    s = exp.summary()
    if d.approve and s["verdict"] != "keep":
        raise HTTPException(409, f"measured verdict is {s['verdict']}; approval refused")
    entry = {"at": time.strftime("%H:%M:%S", time.gmtime()), "adjustment": d.adjustment,
             "decision": "approved" if d.approve else "rejected", "verdict": s["verdict"], "z": s["z"]}
    AUDIT.append(entry)
    return entry


@app.get("/api/audit")
def audit() -> list[dict]:
    return AUDIT[-50:]


@app.get("/api/observability")
def observability() -> dict:
    return {"counters": METRICS.counters, "p95_us": {s: METRICS.p95_us(s) for s in STAGES},
            "recent": list(METRICS.events)[-12:]}


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> str:
    return METRICS.prometheus()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
