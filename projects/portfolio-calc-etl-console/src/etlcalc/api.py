from __future__ import annotations

from pathlib import Path

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import config, engine

app = FastAPI(title="portfolio-calc-etl-console")
INDEX = Path(__file__).with_name("static") / "index.html"


class RunRequest(BaseModel):
    scenario: str = "clean"
    max_weight: float | None = Field(default=None, gt=0, le=1)
    tilt_value: float | None = Field(default=None, ge=0, le=2)
    tilt_profit: float | None = Field(default=None, ge=0, le=2)
    reject_rate_halt: float | None = Field(default=None, ge=0, le=1)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(INDEX.read_text())


@app.get("/api/config")
def get_config() -> dict:
    return {"text": config.load_text(), "parsed": yaml.safe_load(config.load_text()), "scenarios": {k: v["label"] for k, v in engine.SCENARIOS.items()}}


@app.post("/api/run")
def run(req: RunRequest) -> dict:
    if req.scenario not in engine.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    overrides: dict[str, dict] = {}
    for key, section in (("max_weight", "engine"), ("tilt_value", "engine"), ("tilt_profit", "engine"), ("reject_rate_halt", "transform")):
        v = getattr(req, key)
        if v is not None:
            overrides.setdefault(section, {})[key] = v
    try:
        return engine.run(config.load(), req.scenario, overrides)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
