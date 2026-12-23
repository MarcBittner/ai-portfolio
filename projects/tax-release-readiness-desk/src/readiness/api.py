from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import quality
from .billing import CANDIDATE

app = FastAPI(title="Tax release readiness desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class ExceptionRequest(BaseModel):
    obligation: str
    owner: str = Field(max_length=80)
    approver: str = Field(max_length=80)
    reason: str = Field(max_length=500)
    follow_up: date


class Release(BaseModel):
    """The page holds the visitor's choices and sends them each time, so visitors do not share state."""

    build: str = CANDIDATE
    added: list[str] = Field(default_factory=list, max_length=10)
    exceptions: list[ExceptionRequest] = Field(default_factory=list, max_length=10)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.post("/api/readiness")
def readiness(release: Release):
    try:
        result = quality.evaluate(release.build, set(release.added), [e.model_dump() for e in release.exceptions])
    except quality.Refused as refused:
        raise HTTPException(422, str(refused)) from refused
    return result
