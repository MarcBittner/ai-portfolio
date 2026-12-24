"""Serves the built page. The comparison runs in the visitor's browser, so there is no endpoint that takes a file."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="Badge run check", docs_url=None, redoc_url=None, openapi_url=None)
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    hashed = request.url.path.startswith("/assets/") and response.status_code == 200
    response.headers["cache-control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
    # connect-src 'self' makes the promise testable: the page cannot send a guest list to another host.
    response.headers["content-security-policy"] = (
        "default-src 'self'; connect-src 'self'; worker-src 'self' blob:; img-src 'self' data:; "
        "style-src 'self' 'unsafe-inline'; form-action 'none'; frame-ancestors 'self'"
    )
    response.headers["x-content-type-options"] = "nosniff"
    return response


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
