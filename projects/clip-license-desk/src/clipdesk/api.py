from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import desk


@asynccontextmanager
async def lifespan(_: FastAPI):
    desk.state()
    yield


app = FastAPI(title="clip-license-desk", version="0.1.0", lifespan=lifespan)
PAGE = Path(__file__).parent / "static" / "index.html"


class Clip(BaseModel):
    category: Literal["fails", "pets", "stunts", "home fixes", "cooking"]
    seconds: int = Field(ge=1, le=3600)
    vertical: bool
    followers: int = Field(ge=0, le=500_000_000)
    early_shares: int = Field(ge=0, le=10_000_000)
    fee: int = Field(ge=0, le=1_000_000)
    rpm: float = Field(ge=0.01, le=100, allow_inf_nan=False)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/api/data")
def data() -> dict:
    s = desk.state()
    return {k: s[k] for k in ("raw_rows", "kept_rows", "report", "checked", "unchecked")}


@app.get("/api/queue")
def queue(rpm: float = Query(2.0, ge=0.01, le=100, allow_inf_nan=False)) -> list[dict]:
    return desk.queue(rpm)


@app.post("/api/score")
def score(clip: Clip) -> dict:
    d = clip.model_dump()
    return desk.decide(d, d.pop("rpm"))
