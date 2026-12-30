from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import desk
from .data import ARTICLES, LABEL_NAMES, MODELS, PEOPLE

app = FastAPI(title="Cleared model desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Ask(BaseModel):
    person: Literal["dana", "sam", "lee"]
    question: str = Field(min_length=3, max_length=4000)
    hard: bool = False
    model: Literal["auto", "public-chat", "onprem", "cloud-api", "gov-cloud"] = "auto"


class Row(BaseModel):
    team: str = Field(max_length=40)
    blocked: bool
    usd: float = Field(ge=0, le=10)


class Rows(BaseModel):
    rows: list[Row] = Field(default=[], max_length=200)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {"people": {k: {**v, "can_read": [a["id"] for a in desk.readable(v)]} for k, v in PEOPLE.items()},
            "models": [{**m, "max_name": LABEL_NAMES[m["max_label"]]} for m in MODELS],
            "articles": [{"id": a["id"], "title": a["title"], "label_name": LABEL_NAMES[a["label"]], "owner": a["owner"], "reviewed": a["reviewed"],
                          "stale": a["reviewed"] < desk.STALE_BEFORE} for a in ARTICLES]}


@app.post("/api/ask")
def ask(body: Ask):
    return desk.ask(body.person, body.question, body.hard, body.model)


@app.post("/api/report")
def report(body: Rows):
    return desk.report([(r.team, r.blocked, r.usd) for r in body.rows])
