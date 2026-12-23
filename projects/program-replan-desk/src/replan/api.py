from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse

from . import planner

app = FastAPI(title="Program replan desk")
STATIC = Path(__file__).parent / "static"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/plan")
def get_plan(
    slip: Annotated[int, Query(ge=0, le=40)] = 10,
    option: Annotated[str | None, Query(pattern="^(move|narrow|env)$")] = None,
    checked: Annotated[list[str] | None, Query()] = None,
):
    return planner.plan(slip, option, tuple(checked or ()))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
