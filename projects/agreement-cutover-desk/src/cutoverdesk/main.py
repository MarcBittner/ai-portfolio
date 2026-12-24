"""Serves the built screen. All rules run in the browser, so a visitor's files never reach this process."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

DIST = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
# connect-src 'none' makes the browser itself refuse to send the pasted extracts anywhere.
POLICY = ("default-src 'self'; connect-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
          "form-action 'none'; base-uri 'none'")


def create_app(dist: Path = DIST) -> FastAPI:
    app = FastAPI(title="Agreement cutover desk", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        if not request.url.path.startswith("/assets/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/health")
    def health():
        return {"status": "ok"}

    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app()
