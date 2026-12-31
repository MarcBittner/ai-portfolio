"""The page and two calls: the starting settings, and one run of the week. Nothing is stored."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .report import TUNABLE, settings, work_week
from .rules import LINE, POINTS

STATIC = Path(__file__).parent / "static"


class Run(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule: Literal[TUNABLE] = TUNABLE[0]
    points: int = Field(default=POINTS[TUNABLE[0]], ge=0, le=40, strict=True)
    line: int = Field(default=LINE, ge=40, le=130, strict=True)


app = FastAPI(title="Small alarm case replay")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/settings")
def get_settings() -> dict:
    return settings()


@app.post("/api/run")
def run(request: Run) -> dict:
    return work_week(request.rule, request.points, request.line)


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
