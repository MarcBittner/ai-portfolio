from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import data, engine

STATIC = Path(__file__).parent / "static"
MAX_BODY = 10_000

app = FastAPI(title="pilot-engagement-desk", docs_url=None, redoc_url=None)


class Pilot(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    decision: str = Field(max_length=200)
    sponsor: bool
    metric: str = Field(max_length=120)
    baseline: float | None = None
    target: float | None = None
    patients: int = Field(ge=0, le=100_000_000)
    smallest_group: int = Field(ge=0, le=100_000_000)
    freshness_weeks: int = Field(ge=0, le=520)
    approval: Literal["approved", "in_review", "not_asked"]
    use: Literal["internal", "field", "patient"]
    human_review: bool
    weeks: int = Field(ge=1, le=104)


@app.middleware("http")
async def _guard(request: Request, call_next):
    try:
        size = int(request.headers.get("content-length") or 0)
    except ValueError:
        size = MAX_BODY + 1
    if size > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(STATIC / "app.js", media_type="text/javascript")


@app.get("/api/meta")
def meta():
    return {"today": data.TODAY.isoformat(), "examples": data.EXAMPLES}


@app.post("/api/scope")
def scope(pilot: Pilot):
    return engine.scope(pilot.model_dump())


@app.get("/api/portfolio")
def portfolio(done: Annotated[list[str], Query()] = [], met: Annotated[list[str], Query()] = []):  # noqa: B006
    rows = [{"id": e["id"], "client": e["client"], "pilot": e["pilot"], "renewal": e["renewal"], "metric": e["metric"],
             **engine.health(e, done, met), "note": engine.note(e, done, met)} for e in data.ENGAGEMENTS]
    return sorted(rows, key=lambda r: (-engine.RANK[r["status"]], r["renewal_days"]))
