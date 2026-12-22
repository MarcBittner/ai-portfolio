from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import memo, plan, readiness

app = FastAPI(title="Release change options desk")
STATIC = Path(__file__).parent / "static"
Option = Literal["move", "add", "narrow"]


class Changes(BaseModel):
    changes: list[str] = Field(default_factory=list, max_length=10)


class MemoRequest(Changes):
    option: Option


class Approval(MemoRequest):
    text: str = Field(max_length=4000)
    reviewer: str = Field("", max_length=80)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/setup")
def setup() -> dict:
    return {
        "changes": plan.CHANGES,
        "releases": [{"id": r.id, "name": r.name} for r in plan.RELEASES],
    }


@app.post("/api/plan")
def analyse(body: Changes) -> dict:
    return plan.analyse(body.changes)


@app.post("/api/memo")
def write_memo(body: MemoRequest, request: Request) -> dict:
    who = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    visitor = hashlib.sha256(who.encode()).hexdigest()[:16]
    return memo.draft(memo.facts(plan.analyse(body.changes), body.option), visitor)


@app.post("/api/approve")
def approve(body: Approval) -> dict:
    found = memo.problems(body.text, memo.facts(plan.analyse(body.changes), body.option))
    if not body.reviewer.strip():
        found.insert(0, "Enter the name of the person who reviewed it.")
    return {"approved": not found, "problems": found, "reviewer": body.reviewer.strip()}


@app.post("/api/readiness")
def ready(body: readiness.Readiness) -> dict:
    return readiness.check(body)


@app.get("/api/backlog.csv")
def backlog(option: Option = "move", change: Annotated[list[str] | None, Query()] = None) -> PlainTextResponse:
    return PlainTextResponse(plan.backlog_csv(change or [], option), media_type="text/csv",
                             headers={"content-disposition": "attachment; filename=backlog.csv"})
