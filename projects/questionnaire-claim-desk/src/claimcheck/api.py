from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from . import engine

app = FastAPI(title="Questionnaire claim desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    control: Literal[tuple(engine.BY_ID)]
    kind: Literal["check", "accept"]
    role: Literal[tuple(engine.ROLES)] = "security"
    days: int = Field(default=30, ge=1, le=365)


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product: Literal[tuple(engine.PRODUCTS)]
    actions: list[Action] = Field(default=[], max_length=100)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/api/setup")
def setup():
    return {"products": engine.PRODUCTS, "roles": engine.ROLES}


@app.post("/api/review")
def review(body: Review):
    return engine.review(body.product, [a.model_dump() for a in body.actions])
