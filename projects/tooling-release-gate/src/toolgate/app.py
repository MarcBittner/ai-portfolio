from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .review import CHANGE_BY_ID, change_record, review

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Tooling release gate")


class Scenario(BaseModel):
    changes: list[str] = Field(default_factory=list, max_length=20)
    retested: list[str] = Field(default_factory=list, max_length=20)


def _checked(s: Scenario) -> tuple[list[str], list[str]]:
    unknown = sorted(set(s.changes + s.retested) - set(CHANGE_BY_ID))
    if unknown:
        raise HTTPException(422, f"Unknown change: {', '.join(unknown)}")
    stray = sorted(set(s.retested) - set(s.changes))
    if stray:
        raise HTTPException(409, f"Retest recorded for a change that is not applied: {', '.join(stray)}")
    return s.changes, s.retested


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/review")
def post_review(scenario: Scenario):
    return review(*_checked(scenario))


@app.post("/api/change-record", response_class=PlainTextResponse)
def post_change_record(scenario: Scenario):
    changes, retested = _checked(scenario)
    if not changes:
        raise HTTPException(409, "Tick at least one design change first.")
    return change_record(changes, retested)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
