"""Serves the built page. All planning happens in the visitor's browser, so nothing a visitor enters reaches the server."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope


class Page(StaticFiles):
    async def get_response(self, path: str, scope: Scope):
        response = await super().get_response(path, scope)
        # Asset names carry a hash of their content; the page that names them must stay fresh.
        hashed = path.startswith("assets") and response.status_code == 200
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
        return response


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.mount("/", Page(directory=dist, html=True, check_dir=False))
    return app


app = create_app(Path(os.environ.get("WEB_DIST", "web/dist")))
