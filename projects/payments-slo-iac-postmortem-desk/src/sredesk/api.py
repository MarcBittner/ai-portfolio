from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import iac, incident, slo

app = FastAPI(title="Payments SLO, IaC and post-mortem desk")
STATIC = Path(__file__).parent / "static"


class Draft(BaseModel):
    text: str = Field(max_length=6000)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return {"slo": {k: v["title"] for k, v in slo.SCENARIOS.items()}, "drift": iac.DRIFT, "envs": list(iac.ENVS), "incidents": list(incident.INCIDENTS)}


@app.get("/api/slo/{scenario}")
def slo_report(scenario: str):
    if scenario not in slo.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return slo.report(scenario)


@app.get("/api/iac/hcl/{env}", response_class=PlainTextResponse)
def hcl(env: str):
    if env not in iac.ENVS:
        raise HTTPException(404, "unknown environment")
    return iac.render_hcl(env)


@app.get("/api/iac/plan/{env}/{scenario}")
def plan(env: str, scenario: str):
    if env not in iac.ENVS or scenario not in iac.DRIFT:
        raise HTTPException(404, "unknown environment or scenario")
    return {**iac.plan(env, scenario), "policy_problems": iac.policy_check(env)}


@app.get("/api/incident/{scenario}")
def incident_draft(scenario: str):
    if scenario not in incident.INCIDENTS:
        raise HTTPException(404, "unknown incident")
    return incident.draft(scenario)


@app.post("/api/blameless")
def blameless(d: Draft):
    return incident.blameless(d.text)
