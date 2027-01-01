"""One page, one question. The server keeps nothing between requests."""

import functools
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .desk import Desk

STATIC = Path(__file__).parent / "static"


@functools.cache
def desk() -> Desk:
    return Desk()


app = FastAPI(title="Trend toy shelf check", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/check")
def check(level: int = Query(3, ge=1, le=3)):
    return JSONResponse(desk().page(level), headers={"Cache-Control": "no-store"})


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
