"""Serves the built page. All rules run in the browser, so no figure a visitor types reaches this server."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

NOT_FOUND = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Page not found</title>
<body style="font:16px/1.5 system-ui,sans-serif;margin:2rem"><h1>There is no page at this address</h1>
<p><a href="/">Open the program estimate challenge desk</a></p>"""


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health() -> JSONResponse:
        ready = (dist / "index.html").is_file()
        return JSONResponse({"status": "ok" if ready else "page not built"}, status_code=200 if ready else 409)

    @app.api_route("/", methods=["GET", "HEAD"])
    def index() -> FileResponse:
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    app.mount("/assets", StaticFiles(directory=dist / "assets", check_dir=False), name="assets")

    @app.exception_handler(404)
    def not_found(request: Request, error: Exception) -> HTMLResponse:
        return HTMLResponse(NOT_FOUND, status_code=404)

    return app


app = create_app(Path(os.environ.get("WEB_DIST", "web/dist")))
