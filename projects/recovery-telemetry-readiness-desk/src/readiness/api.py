from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from readiness import __version__, ingest, score

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="recovery-telemetry-readiness-desk", version=__version__)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/readiness")
def readiness(drift: bool = False) -> dict:
    ing = ingest.run(drift)
    return {**score.readiness(ing["assets"]), "ingest": {k: ing[k] for k in
            ("log", "calls", "waited_s", "records")}}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
