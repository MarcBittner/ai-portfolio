"""Stateless API: every answer is computed from the request, so visitors never see each other's choices."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from waves import engine

app = FastAPI(title="Hosted upgrade waves", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"


class Params(BaseModel):
    start: date = Field(date(2027, 2, 1), ge=date(2027, 1, 1), le=date(2028, 12, 31))
    start_hour: int = Field(22, ge=18, le=23)
    per_night: int = Field(6, ge=1, le=12)
    canary: int = Field(3, ge=1, le=5)
    follow_sun: bool = True


class Health(Params):
    wave: int = Field(ge=1)
    error_pct: float = Field(ge=0, le=100)
    p95_ms: int = Field(ge=0, le=600000)
    cron_backlog_min: int = Field(ge=0, le=100000)


def _wave(p: dict, n: int) -> dict:
    if not 1 <= n <= len(p["waves"]):
        raise HTTPException(404, f"wave: there is no wave {n}; the plan has {len(p['waves'])}")
    return p["waves"][n - 1]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/plan")
def make_plan(q: Params) -> dict:
    return engine.plan(**q.model_dump())


@app.post("/api/gate")
def gate(h: Health) -> dict:
    p = engine.plan(**h.model_dump(include=set(Params.model_fields)))
    _wave(p, h.wave)
    return engine.gate(p, h.wave, h.error_pct, h.p95_ms, h.cron_backlog_min)


@app.get("/api/export/{kind}", response_class=PlainTextResponse)
def export(kind: Literal["actions", "argocd"], q: Annotated[Params, Query()], wave: Annotated[int, Query(ge=1)] = 1) -> str:
    return engine.export(_wave(engine.plan(**q.model_dump()), wave), kind)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
