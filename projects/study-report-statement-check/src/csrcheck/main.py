"""API and page. Nothing a visitor sends is kept: each request carries its own tables and text."""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, trust
from .check import check
from .read import sentences
from .tables import TableError, Tables, parse

HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
MAX_BODY = 200_000
MAX_SENTENCES = 80
DATA = Path(__file__).parent / "data"
app = FastAPI(title="Study report statement check", docs_url=None, redoc_url=None, openapi_url=None)


class Section(BaseModel):
    tables: str = Field(max_length=80_000)
    text: str = Field(default="", max_length=8_000)
    alpha: float = Field(default=0.05, ge=0.001, le=0.2)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"detail": "This is too long to check in one go."}, 413)
    response = await call_next(request)
    response.headers.update(HEADERS)
    hashed = request.url.path.startswith("/assets/") and response.status_code == 200
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
    return response


@app.exception_handler(RequestValidationError)
async def refused(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    field = str(first["loc"][-1])
    text = {"text": "The section is longer than 8,000 characters. Check it in parts.", "tables": "The tables are longer than 80,000 characters.",
            "alpha": "The significance level must lie between 0.001 and 0.2."}.get(field, "The request could not be read.")
    return JSONResponse({"detail": text}, 422)


@app.exception_handler(TableError)
async def bad_table(_: Request, e: TableError):
    return JSONResponse({"detail": "The tables could not be read.", "faults": e.faults}, 422)


def _read(s: Section) -> Tables:
    if len(sentences(s.text)) > MAX_SENTENCES:
        raise HTTPException(422, f"More than {MAX_SENTENCES} sentences. Check the section in parts.")
    return parse(s.tables)


def _cells(t: Tables) -> list[dict]:
    return [{"id": c.id, "table": c.table, "population": c.population, "measure": c.measure, "visit": c.visit, "arm": c.arm, "stat": c.stat, "shown": c.shown,
             "must": c.must} for c in t.cells]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {"tables": (DATA / "tables.csv").read_text(), "new_cut": (DATA / "tables_new_cut.csv").read_text(),
            "text": (DATA / "draft.txt").read_text().strip(), "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/check")
def check_section(s: Section) -> dict:
    t = _read(s)
    return check(t, s.text, s.alpha) | {"cells": _cells(t), "arms": t.arms}


@app.post("/api/draft")
def write_draft(s: Section) -> dict:
    return ai.draft(_read(s), s.alpha)


@app.post("/api/repair")
def repair_section(s: Section) -> dict:
    return ai.repair(_read(s), s.text, s.alpha)


@app.get("/api/trust")
def labelled() -> dict:
    return trust.labelled()


@app.post("/api/trust")
def one_digit(s: Section) -> dict:
    return trust.one_digit(_read(s), s.text, s.alpha)


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="page")
