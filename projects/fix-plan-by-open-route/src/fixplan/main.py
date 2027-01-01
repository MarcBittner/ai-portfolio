"""Serves the built page. All the work happens in the reader's browser; this process never receives a file."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "connect-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
)

NOTHING_HERE = (
    '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
    '<title>Fix plan by open route</title><h1>There is no page at this address</h1><p><a href="/">Open the plan</a></p></html>'
)


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        answer = await call_next(request)
        answer.headers["Content-Security-Policy"] = POLICY
        answer.headers["X-Content-Type-Options"] = "nosniff"
        answer.headers["Referrer-Policy"] = "no-referrer"
        named = request.url.path.startswith("/assets/") and answer.status_code == 200
        answer.headers["Cache-Control"] = "public, max-age=31536000, immutable" if named else "no-cache"
        return answer

    @app.exception_handler(404)
    async def nothing_here(request: Request, error: Exception) -> HTMLResponse:
        return HTMLResponse(NOTHING_HERE, status_code=404)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/")
    def page() -> FileResponse:
        return FileResponse(dist / "index.html")

    app.mount("/assets", StaticFiles(directory=dist / "assets", check_dir=False))
    return app


app = create_app(Path(os.environ.get("WEB_DIST", "web/dist")))
