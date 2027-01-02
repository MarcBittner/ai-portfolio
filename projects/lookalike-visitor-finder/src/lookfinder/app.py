"""Routes. The server keeps nothing between requests, so visitors cannot see each other's changes."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .engine import PREPARED_PLANS, Engine

STATIC = Path(__file__).resolve().parent / "static"
Amount = Literal["3", "10", "all"]


class Ask(BaseModel):
    visitor: int = Field(ge=1, le=PREPARED_PLANS)
    known: Amount


class Why(Ask):
    method: Literal["count", "model"]
    neighbour: int = Field(ge=1, le=4000)


def create_app():
    app = FastAPI(title="Lookalike visitor finder", docs_url=None, redoc_url=None, openapi_url=None)
    engine = Engine()

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/api/visitor")
    def visitor(visitor: int = 1, known: Amount = "3"):
        if not 1 <= visitor <= PREPARED_PLANS:
            visitor = 1
        return engine.visitor(visitor, known)

    @app.post("/api/find")
    def find(ask: Ask):
        return engine.search(ask.visitor, ask.known)

    @app.post("/api/why")
    def why(ask: Why):
        return engine.why(ask.visitor, ask.known, ask.method, ask.neighbour)

    @app.get("/api/results")
    def results():
        return engine.results

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
