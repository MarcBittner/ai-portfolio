from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from initdesk import core, data

app = FastAPI(title="Initiative desk")


class Idea(BaseModel):
    key: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=4, max_length=80)
    area: str = Field(min_length=2, max_length=40)
    cui: bool
    place: Literal["enclave", "commercial", "outside"]
    mfa: bool
    logging: bool
    review: bool
    moved: bool = False
    hours: int = Field(ge=0, le=5000)
    rate: int = Field(ge=0, le=500)
    build: int = Field(ge=0, le=2_000_000)
    run: int = Field(ge=0, le=2_000_000)
    measured: int | None = Field(default=None, ge=0, le=5000)


class Plan(BaseModel):
    budget: int = Field(ge=0, le=5_000_000)
    ideas: list[Idea] = Field(max_length=30)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/sample")
def sample():
    return {"budget": data.BUDGET, "ideas": [dict(zip(data.FIELDS, row)) for row in data.SEED]}


@app.post("/api/evaluate")
def evaluate(plan: Plan):
    return core.evaluate([i.model_dump() for i in plan.ideas], plan.budget)
