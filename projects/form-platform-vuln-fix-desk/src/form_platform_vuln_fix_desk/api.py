from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import core, scanner

app = FastAPI(title="Form platform vulnerability fix desk")
INDEX = Path(__file__).parent / "static" / "index.html"
Rule = Literal["SQL001", "TEN001", "NET001", "SIG001", "SEC001"]


class Suppression(BaseModel):
    rule: Rule
    file: str = Field("*", max_length=40)
    reason: str = Field("", max_length=300)
    expires: str = Field("", max_length=10)


class Config(BaseModel):
    enabled: list[Rule] = Field(default_factory=lambda: list(scanner.RULES), max_length=10)
    block_at: Literal["critical", "high", "medium"] = "high"
    suppressions: list[Suppression] = Field(default_factory=list, max_length=20)


class Change(BaseModel):
    finding: str = Field(max_length=20)
    candidate: Literal["before", "quick", "after"] = "before"
    config: Config = Field(default_factory=Config)


class Review(Change):
    decision: Literal["approve", "request_changes"]
    reviewer: str = Field("", max_length=80)
    comment: str = Field("", max_length=1000)


def _known(finding):
    if finding not in core.BY_ID:
        raise HTTPException(404, "unknown finding")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(INDEX)


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return JSONResponse(None)


@app.get("/api/queue")
def queue():
    expires = (date.today() + timedelta(days=60)).isoformat()
    return {"findings": core.queue(), "rules": scanner.RULES, "candidates": core.CANDIDATES, "suggested_expiry": expires}


@app.post("/api/evaluate")
def evaluate(change: Change):
    _known(change.finding)
    result = core.evaluate(change.finding, change.candidate, change.config.model_dump())
    return {**result, "change_request": core.change_request(result)}


@app.post("/api/review")
def review(body: Review):
    _known(body.finding)
    return core.review(body.finding, body.candidate, body.config.model_dump(), body.decision, body.reviewer, body.comment)


@app.post("/api/tooling")
def tooling(config: Config):
    return core.tooling(config.model_dump())
