from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import discovery, plan
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="poc-scoping-desk", docs_url=None, redoc_url=None)


class PlanIn(BaseModel):
    notes: str = Field(min_length=1, max_length=6000)
    weights: dict[str, int] | None = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "samples": len(SAMPLES)}


@app.get("/api/samples")
def samples() -> list[dict]:
    return SAMPLES


@app.post("/api/plan")
def api_plan(body: PlanIn) -> dict:
    weights = {k: max(1, min(8, v)) for k, v in (body.weights or {}).items() if k in discovery.CRITERIA}
    try:
        return plan.build(body.notes, weights)
    except (discovery.DiscoveryError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
