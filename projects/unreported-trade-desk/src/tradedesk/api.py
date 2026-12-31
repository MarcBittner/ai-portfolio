from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import pipeline

app = FastAPI(title="Unreported Trade Desk")


class Rules(BaseModel):
    auto_link: int = Field(70, ge=40, le=200)
    review: int = Field(40, ge=20, le=200)
    min_unregistered: int = Field(25000, ge=0, le=10_000_000)
    gap_ratio: float = Field(1.5, ge=1, le=20)


class Request(BaseModel):
    decisions: dict[str, Literal["same", "different"]] = Field(default_factory=dict, max_length=200)
    rules: Rules = Field(default_factory=Rules)
    extra_csv: str = Field("", max_length=4000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/run")
def run(request: Request) -> dict:
    return pipeline.run(request.decisions, request.rules.model_dump(), request.extra_csv)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
