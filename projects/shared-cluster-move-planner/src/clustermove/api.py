from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import planner, render
from .samples import SAMPLE

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="shared-cluster-move-planner", docs_url=None, redoc_url=None)


class PlanIn(BaseModel):
    csv: str = Field(max_length=20000)
    settings: planner.Settings = planner.Settings()


class TenantIn(PlanIn):
    name: str = Field(max_length=40)


def _plan(body: PlanIn) -> dict:
    try:
        return planner.plan(body.csv, body.settings)
    except planner.InputError as error:
        raise HTTPException(422, str(error)) from None


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def sample() -> dict:
    return {"csv": SAMPLE, "nodes": list(planner.NODES)}


@app.post("/api/plan")
def plan(body: PlanIn) -> dict:
    result = _plan(body)
    return {**result, "node_terraform": render.node_pools(result)}


@app.post("/api/tenant")
def tenant(body: TenantIn) -> dict:
    result = _plan(body)
    if body.name not in {t["name"] for t in result["tenants"]}:
        raise HTTPException(422, f"name: {body.name} is not moving in this plan")
    return {"terraform": render.tenant(result, body.name, body.settings)}
