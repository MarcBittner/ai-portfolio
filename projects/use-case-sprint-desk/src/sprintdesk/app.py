import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import engine
from .data import LABS, PAINS

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
app = FastAPI(title="Use case sprint desk")


class Pain(BaseModel):
    key: str = Field(max_length=40)
    name: str = Field(min_length=3, max_length=120)
    per_month: float = Field(ge=0, le=100_000)
    minutes: float = Field(ge=0, le=600)
    ai_share: float = Field(ge=0, le=1)
    review_minutes: float = Field(ge=0, le=600)
    credit_decision: bool
    reviewed: bool
    npi: bool
    approved_tool: bool


class Board(BaseModel):
    rate: float = Field(ge=1, le=1000)
    pains: list[Pain] = Field(min_length=1, max_length=20)


class Saved(BaseModel):
    lab: str
    prompt: Literal["quick", "tight"]


class Own(BaseModel):
    lab: str
    case: str
    answer: str = Field(min_length=3, max_length=4000)


class Book(Saved):
    rate: float = Field(ge=1, le=1000)
    pain: Pain


def _lab(key: str) -> dict:
    if key not in LABS:
        raise HTTPException(404, "lab: unknown")
    return LABS[key]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/start")
def start() -> dict:
    labs = {k: {"name": v["name"], "prompts": v["prompts"],
                "cases": [{f: c[f] for f in ("id", "title", "file")} for c in v["cases"]]} for k, v in LABS.items()}
    return {"pains": PAINS, "labs": labs}


@app.post("/api/rank")
def rank(board: Board) -> dict:
    return {"rows": engine.rank([p.model_dump() for p in board.pains], board.rate)}


@app.post("/api/saved")
def saved(body: Saved) -> dict:
    _lab(body.lab)
    return engine.run_saved(body.lab, body.prompt)


@app.post("/api/check")
def own(body: Own) -> dict:
    case = next((c for c in _lab(body.lab)["cases"] if c["id"] == body.case), None)
    if case is None:
        raise HTTPException(404, "case: unknown")
    return {"checks": engine.check(case, body.answer)}


@app.post("/api/playbook", response_class=PlainTextResponse)
def book(body: Book) -> str:
    _lab(body.lab)
    if body.pain.key != body.lab:
        raise HTTPException(422, "pain: does not match the lab")
    return engine.playbook(body.lab, body.prompt, body.pain.model_dump(), body.rate)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")
