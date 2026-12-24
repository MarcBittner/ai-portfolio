"""Serves the built page. The forecast itself runs in the visitor's browser."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
# connect-src 'none' helps keep a pasted tenant export in the tab: the browser refuses fetch, beacons and sockets.
POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; "
    "connect-src 'none'; form-action 'none'; base-uri 'none'"
)

LOST = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>No such page</title>
<body style="font: 16px system-ui, sans-serif; margin: 2rem"><h1>No such page</h1>
<p><a href="/">Open the compliance lockout forecast</a></p></body></html>"""


def create_app(web: Path = WEB) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if not request.url.path.startswith("/assets/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.exception_handler(404)
    async def lost(request: Request, exc: Exception) -> HTMLResponse:
        return HTMLResponse(LOST, status_code=404)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True))
    return app


app = create_app()
