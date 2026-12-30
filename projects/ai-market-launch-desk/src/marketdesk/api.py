"""Stateless: the browser holds the draft, so one visitor never changes another's page."""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core
from .data import CHOICES, FIELDS

app = FastAPI(title="AI market launch desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Weights(BaseModel):
    volume: float = Field(1.0, ge=0, le=3)
    growth: float = Field(1.0, ge=0, le=3)
    clear: float = Field(1.0, ge=0, le=3)
    near: float = Field(1.0, ge=0, le=3)


class Draft(BaseModel):
    topic: str = Field(max_length=40)
    question: str = Field(max_length=300)
    source: str = Field("", max_length=120)
    cutoff: str = Field("", max_length=60)
    choices: dict[str, str] = Field(default_factory=dict, max_length=8)
    budget: int = Field(2000, ge=0, le=20000)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/board")
def board(weights: Weights) -> dict:
    return {"topics": core.rank(weights.model_dump()), "choices": {k: {"label": v[0], "options": v[1]} for k, v in CHOICES.items()}, "fields": FIELDS}


@app.post("/api/check")
def check(draft: Draft) -> dict:
    """No launch plan or post text until the rules have no finding."""
    row = core.topic(draft.topic)
    if not row:
        raise HTTPException(404, "unknown topic")
    findings = core.lint(row["kind"], draft.question, draft.source, draft.cutoff, draft.choices)
    ready = not findings
    return {"findings": findings, "cases": core.cases(row["kind"], draft.choices), "ready": ready, "where": row["where"],
            "plan": core.plan(draft.budget) if ready else None, "posts": core.posts(draft.question, draft.source, draft.cutoff) if ready else None}
