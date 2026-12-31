from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from . import engine

app = FastAPI(title="Acquisition security gate desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    finding: Literal[tuple(engine.FINDINGS)]
    kind: Literal["statement", "record", "accept"]
    role: Literal[tuple(engine.ROLES)] = "director"
    days: int = Field(default=30, ge=1, le=365)


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    company: Literal[tuple(engine.COMPANIES)]
    actions: list[Action] = Field(default=[], max_length=100)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/api/setup")
def setup():
    return {"companies": {k: v["name"] for k, v in engine.COMPANIES.items()}, "roles": engine.ROLES}


@app.post("/api/review")
def review(body: Review):
    return engine.review(body.company, [a.model_dump() for a in body.actions])
