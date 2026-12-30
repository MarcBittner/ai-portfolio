"""Serves the built page. All data and all queries stay in the visitor's browser."""
import mimetypes
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

mimetypes.add_type("application/wasm", ".wasm")
DIST = Path(__file__).resolve().parents[2] / "web" / "dist"

app = FastAPI(title="Coach Memory Bench", docs_url=None, redoc_url=None)


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
