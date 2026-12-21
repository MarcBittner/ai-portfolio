from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import fleet as fl
from . import runbooks, tfplan
from .samples import SAMPLES

app = FastAPI(title="Postgres runbook and Terraform desk")
FLEET = fl.fresh()
AUDIT: list[dict] = []


class RunIn(BaseModel):
    runbook: str
    database: str
    apply: bool = False
    inject_failure: bool = False


class PlanIn(BaseModel):
    plan: dict


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/fleet")
def get_fleet() -> list:
    return fl.view(FLEET)


@app.post("/api/reset")
def reset() -> dict:
    FLEET.clear()
    FLEET.update(fl.fresh())
    AUDIT.clear()
    return {"ok": True}


@app.get("/api/runbooks")
def get_runbooks() -> list:
    return runbooks.catalog()


@app.post("/api/run")
def run(body: RunIn) -> dict:
    if body.runbook not in runbooks.RUNBOOKS:
        raise HTTPException(404, "unknown runbook")
    db = FLEET.get(body.database)
    if db is None:
        raise HTTPException(404, "unknown database")
    result, new = runbooks.run(body.runbook, db, apply=body.apply, inject_failure=body.inject_failure)
    FLEET[body.database] = new
    if body.runbook == "resize" and result["outcome"] in ("dry-run", "applied") and result["log"]:
        target = db.instance_class if result["outcome"] == "dry-run" else new.instance_class
        before = fl.CLASSES[fl.CLASSES.index(target) - 1] if result["outcome"] == "applied" else db.instance_class
        after = fl.CLASSES[fl.CLASSES.index(db.instance_class) + 1] if result["outcome"] == "dry-run" else target
        result["terraform_plan"] = tfplan.plan_for_resize(db.name, before, after, apply_immediately=False)
    AUDIT.append({"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "database": body.database, "runbook": body.runbook, "outcome": result["outcome"]})
    del AUDIT[:-20]
    return result


@app.get("/api/audit")
def audit() -> list:
    return AUDIT[::-1]


@app.get("/api/samples")
def samples() -> dict:
    return SAMPLES


@app.post("/api/gate")
def gate(body: PlanIn) -> dict:
    if len(str(body.plan)) > 200_000:
        raise HTTPException(413, "plan too large for this demo")
    try:
        return tfplan.gate(body.plan).as_dict()
    except tfplan.BadPlan as exc:
        raise HTTPException(422, str(exc)) from exc
