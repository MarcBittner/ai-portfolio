from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from change_router import __version__, engine, evaluate
from change_router.data import REQUESTS, ROUTES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Customer AI change router", version=__version__)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "requests": len(REQUESTS)}


@app.get("/api/requests")
def requests() -> dict:
    return {"requests": [{"id": r["id"], "title": r["title"]} for r in REQUESTS], "routes": ROUTES}


@app.get("/api/requests/{rid}")
def request_one(rid: str) -> dict:
    a = engine.one(rid)
    if a is None:
        raise HTTPException(404, f"unknown request {rid!r}")
    return a


class Custom(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    core: bool
    generic: int = Field(ge=0, le=5)
    values_only: bool = False
    model: bool = False
    pii: bool = False


@app.post("/api/route")
def route(c: Custom) -> dict:
    return engine.custom(c.title, c.core, c.generic, c.values_only and not c.core, c.model, c.pii)


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.report()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
