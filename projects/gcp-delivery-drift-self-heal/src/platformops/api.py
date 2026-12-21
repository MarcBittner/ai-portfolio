from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse

from . import iac, ops, pipeline
from .catalog import ENVIRONMENTS, SERVICES

app = FastAPI(title="GCP delivery, drift and self-heal")
STATIC = Path(__file__).parent / "static"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/services")
def services():
    return {"services": SERVICES, "scenarios": pipeline.SCENARIOS}


@app.get("/api/pipeline/{sid}/workflow", response_class=PlainTextResponse)
def workflow(sid: str):
    try:
        return pipeline.workflow_yaml(sid)
    except KeyError:
        raise HTTPException(404, "unknown service") from None


@app.get("/api/pipeline/{sid}/run/{scenario}")
def pipeline_run(sid: str, scenario: str):
    if scenario not in pipeline.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    try:
        return pipeline.run(sid, scenario)
    except KeyError:
        raise HTTPException(404, "unknown service") from None


@app.get("/api/iac/hcl/{env}", response_class=PlainTextResponse)
def hcl(env: str):
    if env not in ENVIRONMENTS:
        raise HTTPException(404, "unknown environment")
    return iac.render_hcl(env)


@app.get("/api/iac/fingerprint/{env}")
def fingerprint(env: str):
    if env not in ENVIRONMENTS:
        raise HTTPException(404, "unknown environment")
    return {"env": env, "fingerprint": iac.fingerprint(env)}


@app.get("/api/iac/drift/{scenario}")
def drift(scenario: str):
    try:
        return iac.report(scenario)
    except KeyError:
        raise HTTPException(404, "unknown drift scenario") from None


@app.get("/api/iac/scenarios")
def drift_scenarios():
    return iac.DRIFT


@app.get("/api/ops/scenarios")
def ops_scenarios():
    return {k: v["title"] for k, v in ops.SCENARIOS.items()}


@app.get("/api/ops/run/{key}")
def ops_run(key: str):
    if key not in ops.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return ops.run(key)


@app.get("/api/ops/coverage")
def ops_coverage():
    return ops.coverage()
