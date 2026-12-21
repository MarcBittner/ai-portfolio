from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data

app = FastAPI(title="proxmox-ceph-platform-ops-desk")
STATIC = Path(__file__).parent / "static"


class PlanIn(BaseModel):
    ids: list[str] = Field(max_length=100)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/estate")
def estate():
    return data.estate()


@app.get("/api/ceph")
def ceph():
    return data.clusters()


@app.get("/api/performance")
def performance():
    return data.performance()


@app.get("/api/incidents")
def incidents():
    return data.incidents()


@app.get("/api/incidents/{iid}")
def incident(iid: str):
    try:
        return data.incident(iid)
    except KeyError:
        raise HTTPException(404, f"unknown incident {iid}") from None


@app.get("/api/rightsizing")
def rightsizing():
    return data.workloads()


@app.post("/api/rightsizing/plan")
def plan(body: PlanIn):
    try:
        return data.plan(body.ids)
    except KeyError as e:
        raise HTTPException(404, f"unknown workload {e.args[0]}") from None


@app.get("/api/bills")
def bills():
    return {**data.bills(), "past_changes": data.past_changes()}
