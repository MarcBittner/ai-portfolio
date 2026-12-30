from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import engine

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Cited answer bench", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

Version = Query(1, ge=1, le=2)
Size = Query(2, ge=1, le=4)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/ask")
def ask(q: str = Query(..., min_length=3, max_length=300), version: int = Version, size: int = Size):
    return engine.answer(q, version, size)


@app.get("/api/eval")
def evaluation(version: int = Version, size: int = Size):
    return engine.evaluate(version, size)


@app.get("/api/drift")
def drifted(size: int = Size):
    return engine.drift(size)
