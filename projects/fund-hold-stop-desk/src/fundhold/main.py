"""Serves the built page. The plan is worked out in the browser, so nothing a visitor types arrives here."""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "connect-src 'none'; form-action 'none'; base-uri 'none'"
)

NOT_HERE = (
    '<!doctype html><html lang="en"><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1"><title>Not here</title>'
    '<p>There is no page here. <a href="/">Open the desk</a></p></html>'
)

app = FastAPI(title="Fund, hold or stop desk", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    # Built files carry a hash in their name; the page itself must be fresh or it asks for files that are gone.
    fresh = not request.url.path.startswith("/assets/") or response.status_code != 200
    response.headers["Cache-Control"] = "no-cache" if fresh else "public, max-age=31536000, immutable"
    return response


@app.get("/health")
def health():
    ready = (DIST / "index.html").is_file()
    return JSONResponse({"status": "ok" if ready else "page is not built"}, 200 if ready else 500)


@app.exception_handler(404)
async def missing(request, exc):
    return HTMLResponse(NOT_HERE, 404)


app.mount("/", StaticFiles(directory=DIST, html=True, check_dir=False))
