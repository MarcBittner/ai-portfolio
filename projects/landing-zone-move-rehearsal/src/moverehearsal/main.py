"""Serves the built page. There is no route that accepts data: logs and policies stay in the reader's browser."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

DIST = Path(os.environ.get("WEB_DIST") or Path(__file__).resolve().parents[2] / "web" / "dist")

# connect-src 'none' makes the browser itself refuse to send a pasted log anywhere, this server included.
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "connect-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
)

app = FastAPI(title="Landing zone move rehearsal", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# check_dir=False: the Python tests run before the page is built.
app.mount("/", StaticFiles(directory=DIST, html=True, check_dir=False), name="web")
