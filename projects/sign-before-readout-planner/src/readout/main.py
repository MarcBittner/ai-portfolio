"""Serves the built page. The plan itself is worked out in the browser, so nothing a visitor enters arrives here."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope


class Pages(StaticFiles):
    async def get_response(self, path: str, scope: Scope):
        response = await super().get_response(path, scope)
        # The page names its scripts by content, so only the page itself may go stale.
        fixed = path.startswith("assets/")
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if fixed else "no-cache"
        return response


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(title="Sign before the readout", docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    async def health():
        return {"ok": True}

    if dist.is_dir():
        app.mount("/", Pages(directory=dist, html=True))
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist")))
