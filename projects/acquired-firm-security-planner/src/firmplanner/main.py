"""Serves the built page. The plan is worked out in the visitor's browser, so nothing is kept here."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(title="Acquired firm security planner", docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.exception_handler(404)
    def not_found(request: Request, _: HTTPException):
        """There is one page, so a mistyped address leads to it."""
        if request.method == "GET" and not request.url.path.startswith("/assets/"):
            return RedirectResponse("/")
        return JSONResponse({"problem": "There is nothing at this address."}, 404)

    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist")))
