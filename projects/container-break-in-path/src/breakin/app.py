"""The web app. It keeps nothing: each request carries the changes its visitor applied."""

from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine, fixes
from .files import load, original

app = FastAPI(title="Container break-in path", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "web" / "index.html"


class Ask(BaseModel):
    start: Literal["storefront", "report-mailer", "image-resizer", "orders-api"]
    applied: list[Annotated[str, Field(max_length=100)]] = Field(default=[], max_length=4)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


def _replay(applied):
    """The files with the visitor's changes, accepting only changes this program itself offered."""
    texts, done = original(), []
    for wanted in applied:
        start, _, key = wanted.partition(":")
        best = fixes.recommend(texts, start).chosen if start in engine.STARTS else None
        if best is None or best.key != key:
            raise HTTPException(409, "That change is not one this page offered. Press “Reset sample data”.")
        texts = fixes.apply(texts, best)
        done.append(best)
    return texts, done


@app.post("/api/run")
def run(ask: Ask):
    texts, done = _replay(ask.applied)
    shop = load(texts)
    result = engine.analyse(shop, ask.start)
    found = fixes.recommend(texts, ask.start)
    fix = None
    if found.chosen:
        fix = {**asdict(found.chosen), "id": f"{ask.start}:{found.chosen.key}"}
    return {
        "start": ask.start,
        "outcome": result.way.target if result.way else "nowhere",
        "ways": [asdict(w) for w in result.ways],
        "closed": [asdict(c) for c in result.closed],
        "fix": fix,
        "tried": [asdict(c) for c in found.tried if not found.chosen or c.key != found.chosen.key],
        "needs": [{"text": n["text"], "ok": engine.check_need(shop, n)} for n in shop.needs],
        "changes": [asdict(c) for c in done],
        "files": texts,
    }
