"""Serves the built page. The replay runs in the browser, so no roster and no alert log arrives here."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope


class Pages(StaticFiles):
    async def get_response(self, path: str, scope: Scope):
        response = await super().get_response(path, scope)
        # Scripts carry their content in the name; the page itself must not go stale.
        fixed = path.startswith("assets/") and response.status_code == 200
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if fixed else "no-cache"
        return response


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(title="Alert coverage replay", docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    async def health():
        return {"ok": True}

    if dist.is_dir():
        app.mount("/", Pages(directory=dist, html=True))
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist")))
