from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import review as rv
from .data import CLOUDS, PILOTS, PRICE_IN, PRICE_OUT

app = FastAPI(title="Stalled pilot review", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Facts(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    volume: int = Field(ge=1, le=10_000_000)
    minutes: float = Field(gt=0, le=600)
    rate: float = Field(gt=0, le=1000)
    review_minutes: float = Field(ge=0, le=600)
    tokens_in: int = Field(ge=0, le=1_000_000)
    tokens_out: int = Field(ge=0, le=200_000)
    test_cases: int = Field(ge=1, le=1_000_000)
    test_correct: int = Field(ge=0, le=1_000_000)
    target_pct: float = Field(gt=0, le=100)
    run_cost: float = Field(ge=0, le=1e7)
    needs_documents: bool
    takes_actions: bool
    fixed_format: bool
    owner: bool
    baseline: bool
    data_approved: bool
    personal_data: bool
    redaction: bool
    human_review: bool
    rollback: bool
    monitoring: bool
    spend_cap: bool

    @model_validator(mode="after")
    def correct_within_cases(self):
        if self.test_correct > self.test_cases:
            raise ValueError("test_correct cannot be more than test_cases")
        return self


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    facts: Facts
    cloud: Literal["azure", "aws", "gcp"] = "azure"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE.read_text()


@app.get("/api/pilots")
def pilots():
    return {"pilots": PILOTS, "clouds": {k: v["label"] for k, v in CLOUDS.items()},
            "price": {"in": PRICE_IN, "out": PRICE_OUT}}


@app.post("/api/review")
def review(ask: Ask):
    return rv.review(ask.facts.model_dump(), ask.cloud)


@app.post("/api/pilots/{pilot_id}/note")
def note(pilot_id: str, ask: Ask):
    if pilot_id not in PILOTS:
        raise HTTPException(404, "No such pilot")
    return {"text": rv.note(PILOTS[pilot_id], rv.review(ask.facts.model_dump(), ask.cloud))}
