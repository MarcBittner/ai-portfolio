"""Serves the built page. Audit logs and patient lists are read in the browser and never reach this server."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

# connect-src and form-action 'none' make the browser itself refuse to send a loaded log anywhere.
POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'self'"
)

NOT_FOUND = (
    '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
    '<title>Page not found</title><h1>There is no page at this address.</h1>'
    '<p><a href="/">Open the mailbox breach scope desk</a></p></html>'
)


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def lock_the_page(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = POLICY
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(404)
    async def not_found(request: Request, exc: HTTPException) -> HTMLResponse:
        return HTMLResponse(NOT_FOUND, status_code=404, headers={"Cache-Control": "private, no-store"})

    @app.api_route("/health", methods=["GET", "HEAD"])
    def health() -> JSONResponse:
        ready = (dist / "index.html").is_file()
        return JSONResponse({"status": "ok" if ready else "page not built"}, status_code=200 if ready else 409)

    @app.api_route("/", methods=["GET", "HEAD"])
    def index() -> FileResponse:
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    app.mount("/assets", StaticFiles(directory=dist / "assets", check_dir=False), name="assets")
    return app


app = create_app(Path(os.environ.get("WEB_DIST", "web/dist")))
