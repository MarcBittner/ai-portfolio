from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import engine

app = FastAPI(title="Release train", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Action(BaseModel):
    type: str = Field(pattern="^(promote|fix|approve)$")
    value: str | None = Field(default=None, max_length=40)


class History(BaseModel):
    actions: list[Action] = Field(default_factory=list, max_length=200)


class Tamper(History):
    record: int = Field(ge=1)


def plain(history: History) -> list[dict]:
    return [a.model_dump() for a in history.actions]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.post("/api/view")
def view(history: History) -> dict:
    return engine.replay(plain(history))


@app.post("/api/evidence", response_class=PlainTextResponse)
def evidence(history: History) -> str:
    return engine.evidence(plain(history))


@app.post("/api/tamper")
def tamper(request: Tamper) -> dict:
    records = engine.replay(plain(request))["log"]
    n = min(request.record, len(records))
    records[n - 1]["event"] += " (edited afterwards)"
    return {"edited": n, "broken_at": engine.verify(records)}
