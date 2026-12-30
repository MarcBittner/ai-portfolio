from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .chip import Chip
from .compiler import compile_model
from .ir import MAX_CHARS, CompileError
from .passes import PASSES
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"


class Request_(BaseModel):
    source: str = Field(max_length=MAX_CHARS)
    passes: list[str] = Field(default_factory=lambda: list(PASSES), max_length=10)
    rows: int = Field(default=512, ge=32, le=4096)
    cols: int = Field(default=512, ge=32, le=4096)
    arrays: int = Field(default=64, ge=1, le=4096)
    weight_bits: int = Field(default=4, ge=2, le=8)
    input_bits: int = Field(default=8, ge=1, le=16)
    replicate: bool = True
    bug: bool = False


def create_app() -> FastAPI:
    app = FastAPI(title="In-memory graph compiler", docs_url=None, redoc_url=None)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.exception_handler(CompileError)
    def refused(_: Request, exc: CompileError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=422)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/options")
    def options() -> dict:
        return {
            "samples": [{"id": k, "title": t, "source": s} for k, (t, s) in SAMPLES.items()],
            "passes": [{"id": k, "title": t} for k, (_, t) in PASSES.items()],
        }

    @app.post("/api/compile")
    def compile_(body: Request_) -> dict:
        chip = Chip(body.rows, body.cols, body.arrays, body.weight_bits, body.input_bits)
        return compile_model(body.source, chip, body.passes, bug=body.bug, replicate=body.replicate)

    return app


app = create_app()
