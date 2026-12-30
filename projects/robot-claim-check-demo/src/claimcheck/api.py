from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator

from . import data, engine

app = FastAPI(title="robot-claim-check", version="0.1.0")
STATIC = Path(__file__).parent / "static"

Pct = Annotated[float, Field(gt=0, lt=100)]
Count = Annotated[int, Field(ge=0, le=1_000_000)]
Trials = Annotated[int, Field(ge=1, le=1_000_000)]
Ms = Annotated[float, Field(ge=0, le=600_000, allow_inf_nan=False)]


class Success(BaseModel):
    claimed_pct: Pct
    successes: Count
    trials: Trials
    left_out: Count = 0

    @model_validator(mode="after")
    def fits(self):
        if self.successes > self.trials:
            raise ValueError("successes cannot be more than trials")
        return self


class Unseen(BaseModel):
    claimed_pct: Pct
    seen_successes: Count
    seen_trials: Trials
    new_successes: Count
    new_trials: Trials

    @model_validator(mode="after")
    def fits(self):
        if self.seen_successes > self.seen_trials or self.new_successes > self.new_trials:
            raise ValueError("successes cannot be more than trials")
        return self


class Latency(BaseModel):
    budget_ms: Annotated[float, Field(gt=0, le=600_000)]
    samples_ms: Annotated[list[Ms], Field(min_length=1, max_length=20_000)]


class Autonomy(BaseModel):
    claimed_per_hour: Annotated[float, Field(ge=0.001, le=1000)]
    hours: Annotated[float, Field(gt=0, le=1_000_000)]
    interventions: Annotated[int, Field(ge=0, le=2000)]


class Deal(BaseModel):
    name: Annotated[str, Field(max_length=80)] = "Unnamed company"
    success: Success | None = None
    unseen: Unseen | None = None
    latency: Latency | None = None
    autonomy: Autonomy | None = None

    @model_validator(mode="after")
    def some(self):
        if not any((self.success, self.unseen, self.latency, self.autonomy)):
            raise ValueError("fill in at least one claim")
        return self


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True}


@app.get("/api/samples")
def samples() -> list[dict]:
    return data.SAMPLES


@app.post("/api/review")
def review(deal: Deal) -> dict:
    return engine.review(deal.model_dump())


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
