"""Serves the built page and the sample captures. The analysis runs in the browser; there is no route that takes a file."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
POLICY = (
    "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; "
    "form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
)

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    # Only the built scripts and styles carry a content hash in their names.
    hashed = request.url.path.startswith("/assets/") and response.status_code == 200
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "private, no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


app.mount("/", StaticFiles(directory=DIST, html=True, check_dir=False))
