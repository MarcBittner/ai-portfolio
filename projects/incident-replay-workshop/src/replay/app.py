from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import teach, workflow
from .scenarios import ACTIONS, PAGE_MINUTE, SCENARIOS, SLO
from .sim import MAX_STEPS, manual_steps, replay

STATIC = Path(__file__).parent / "static"
Scenario = Literal["checkout", "notifications", "search"]
Action = Literal["declare", "status", "deploys", "logs", "database", "rollback", "quarantine", "stop_job",
                 "restart", "scale", "failover"]

app = FastAPI(title="Incident replay workshop")


class Run(BaseModel):
    scenario: Scenario
    actions: list[Action] = Field(default_factory=list, max_length=MAX_STEPS)


class Teach(Run):
    format: Literal["review", "talk", "workshop"] = "review"


class Workflow(BaseModel):
    declare: bool = True
    check_first: bool = True
    approval: bool = True


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/catalog")
def catalog():
    public = ("title", "service", "severity", "requests_per_minute")
    return {"slo": SLO, "page_minute": PAGE_MINUTE, "actions": ACTIONS,
            "scenarios": {k: {f: v[f] for f in public} for k, v in SCENARIOS.items()}}


@app.post("/api/run")
def run(body: Run):
    return replay(body.scenario, manual_steps(body.actions))


@app.post("/api/workflow")
def run_workflow(body: Workflow):
    return workflow.compare(body.declare, body.check_first, body.approval)


@app.post("/api/teach")
def write_material(body: Teach):
    result = replay(body.scenario, manual_steps(body.actions))
    if result["resolved_minute"] is None:
        raise HTTPException(409, "Resolve the incident first.")
    return {"markdown": teach.FORMATS[body.format](result)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
