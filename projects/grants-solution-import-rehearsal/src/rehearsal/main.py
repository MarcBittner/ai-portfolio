"""Serves the built page. Solution files are read in the browser and are never sent here."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

DIST = Path(os.environ.get("WEB_DIST") or Path(__file__).resolve().parents[2] / "web" / "dist")

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    hashed = request.url.path.startswith("/assets/") and response.status_code == 200
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
    # connect-src 'none' makes the browser enforce that an opened solution file stays on the visitor's machine.
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; connect-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; base-uri 'none'; form-action 'none'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


app.mount("/", StaticFiles(directory=DIST, html=True, check_dir=False))
