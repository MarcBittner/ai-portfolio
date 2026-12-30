from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="Platform gate tuning desk")
STATIC = Path(__file__).parent / "static"


class Setting(BaseModel):
    modes: dict[str, Literal["block", "warn", "off"]] = {}
    quiet: list[str] = Field(default=[], max_length=20)
    csv: str = Field(default="", max_length=100_000)


def builds_of(body: Setting):
    if not body.csv.strip():
        return None
    try:
        return core.parse_csv(body.csv)
    except ValueError as err:
        raise HTTPException(422, f"csv: {err}") from err


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/gates")
def gates():
    return core.GATES


@app.post("/api/replay")
def replay(body: Setting):
    builds = builds_of(body)
    return {**core.replay(body.modes, body.quiet, builds), "policy": core.policy(body.modes, body.quiet, builds)}


@app.post("/api/recommend")
def recommend(body: Setting):
    return core.recommend(builds_of(body))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
