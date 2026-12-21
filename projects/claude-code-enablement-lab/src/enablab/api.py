from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import lab, ladder, patterns

app = FastAPI(title="Claude Code enablement lab")
library = patterns.Library()


class AssessIn(BaseModel):
    answers: dict[str, list[bool]]


class GradeIn(BaseModel):
    text: str = Field(max_length=lab.MAX_CHARS + 1000)


class EngagementIn(BaseModel):
    pattern: str = Field(min_length=2, max_length=60)
    sector: str = Field(min_length=2, max_length=60)
    outcome: str
    weeks_to_first_value: int
    note: str = Field("", max_length=200)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/ladder")
def get_ladder() -> dict:
    return {"levels": ladder.LEVELS, "surfaces": ladder.SURFACES}


@app.post("/api/assess")
def assess(body: AssessIn) -> dict:
    try:
        return ladder.assess(body.answers)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/lab/samples")
def samples() -> dict:
    return {"weak": lab.WEAK, "strong": lab.STRONG}


@app.post("/api/lab/grade")
def grade(body: GradeIn) -> dict:
    try:
        return lab.grade(body.text)
    except ValueError as exc:
        raise HTTPException(413, str(exc)) from exc


@app.get("/api/patterns")
def get_patterns() -> dict:
    return {"patterns": library.summary(), "rule": f"promoted at {patterns.PROMOTE_MIN_ENGAGEMENTS}+ engagements and {int(patterns.PROMOTE_MIN_SUCCESS * 100)}%+ success"}


@app.post("/api/patterns/engagement")
def add_engagement(body: EngagementIn) -> dict:
    if len(library.items) >= 200:
        raise HTTPException(429, "demo library is full; restart resets it")
    try:
        library.add(patterns.Engagement(body.pattern.strip().lower().replace(" ", "-"), body.sector.strip().lower(), body.outcome, body.weeks_to_first_value, body.note))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return get_patterns()


@app.get("/api/patterns/methodology")
def methodology() -> dict:
    return {"markdown": library.methodology()}
