import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse, Response

from . import engine, observability
from .domain import CHANGES, SCENARIOS

app = FastAPI(title="Study read SLO desk")
STATIC = Path(__file__).parent / "static"
DEFAULT_SCENARIO = os.environ.get("SCENARIO", "normal")


def _known(value: str, table: dict, what: str) -> str:
    if value not in table:
        raise HTTPException(404, f"unknown {what}")
    return value


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/options")
def options():
    return {
        "scenarios": {k: v["label"] for k, v in SCENARIOS.items()},
        "changes": {k: {"label": v["label"], "fix": v["fix"]} for k, v in CHANGES.items()},
    }


@app.get("/api/state")
def state(scenario: str = "normal"):
    _known(scenario, SCENARIOS, "scenario")
    return {**engine.snapshot(scenario), "messages": engine.messages(scenario), "night": engine.night_example()}


@app.get("/api/gate")
def gate(change: str, scenario: str = "normal", fix: bool | None = Query(None)):
    _known(scenario, SCENARIOS, "scenario")
    return engine.release_gate(scenario, _known(change, CHANGES, "change"), fix)


@app.get("/metrics", response_class=PlainTextResponse)
def metrics(scenario: str = DEFAULT_SCENARIO):
    return observability.metrics(_known(scenario, SCENARIOS, "scenario"))


@app.get("/prometheus/rules.yaml", response_class=PlainTextResponse)
def rules():
    return observability.rules()


@app.get("/grafana/dashboard.json")
def dashboard():
    return Response(json.dumps(observability.dashboard(), indent=2), media_type="application/json")
