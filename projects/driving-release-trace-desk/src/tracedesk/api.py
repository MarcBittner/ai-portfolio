from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import rules
from .data import RELEASES

app = FastAPI(title="Driving release trace desk")
STATIC = Path(__file__).parent / "static"


class Action(BaseModel):
    type: Literal["fix", "change"]
    key: str = Field(max_length=40)
    cause: str = Field(default="", max_length=300)
    action: str = Field(default="", max_length=300)


class Review(BaseModel):
    release: str
    actions: list[Action] = Field(default_factory=list, max_length=60)


def _run(body: Review) -> dict:
    if body.release not in RELEASES:
        raise HTTPException(404, "unknown release")
    if any(a.type == "fix" and not (a.cause.strip() and a.action.strip()) for a in body.actions):
        raise HTTPException(422, "a finding closes only with a root cause and a corrective action")
    return rules.evaluate(body.release, [a.model_dump() for a in body.actions])


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/releases")
def releases() -> list[dict]:
    return [{"id": i, "title": r["title"]} for i, r in RELEASES.items()]


@app.post("/api/review")
def review(body: Review) -> dict:
    return _run(body)


@app.post("/api/packet", response_class=PlainTextResponse)
def packet(body: Review) -> str:
    return rules.packet(_run(body))
