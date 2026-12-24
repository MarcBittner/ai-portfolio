"""Serves the built page. All rules run in the browser, so no figure a visitor types reaches this server."""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health() -> JSONResponse:
        ready = (dist / "index.html").is_file()
        return JSONResponse({"status": "ok" if ready else "page not built"}, status_code=200 if ready else 409)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    app.mount("/assets", StaticFiles(directory=dist / "assets", check_dir=False), name="assets")
    return app


app = create_app(Path(os.environ.get("WEB_DIST", "web/dist")))
