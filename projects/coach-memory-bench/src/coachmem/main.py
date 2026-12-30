"""Serves the built page. All data and all queries stay in the visitor's browser."""
import mimetypes
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

mimetypes.add_type("application/wasm", ".wasm")
DIST = Path(__file__).resolve().parents[2] / "web" / "dist"

app = FastAPI(title="Coach Memory Bench", docs_url=None, redoc_url=None)


@app.middleware("http")
async def cache_assets(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/assets/") and response.status_code == 200:
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


def web_files(directory: Path) -> StaticFiles:
    return StaticFiles(directory=directory, html=True)


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


if DIST.is_dir():
    app.mount("/", web_files(DIST), name="web")
