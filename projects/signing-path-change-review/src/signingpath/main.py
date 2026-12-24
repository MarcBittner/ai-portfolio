"""Serves the built page. The review itself runs in the visitor's browser."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

HEADERS = {
    # connect-src 'none' lets the browser enforce that nothing pasted into the page is sent anywhere.
    "Content-Security-Policy": "default-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(title="signing-path-change-review", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def secure_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    @app.get("/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/")
    def index():
        page = dist / "index.html"
        if not page.is_file():
            return PlainTextResponse("The page has not been built. Run npm run build in web/.", status_code=503)
        return FileResponse(page, headers={"Cache-Control": "no-cache"})

    app.mount("/assets", StaticFiles(directory=dist / "assets", check_dir=False), name="assets")
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist")))
