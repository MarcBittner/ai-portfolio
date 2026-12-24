"""Serves the built app. The whole check runs in the browser, so the server holds no visitor data."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse

# The script is same-origin only. Lightning Web Components add their scoped styles at run time.
HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src data:; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
ASSETS = {"main.js": "text/javascript"}


def create_app(web: Path | None = None) -> FastAPI:
    root = web or Path(os.environ.get("WEB_DIR") or Path(__file__).resolve().parents[2] / "web" / "dist")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def secure(request: Request, call_next):
        response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    @app.api_route("/health", methods=["GET", "HEAD"])
    def health():
        return {"status": "ok"}

    @app.api_route("/", methods=["GET", "HEAD"])
    def page():
        index = root / "index.html"
        if not index.is_file():
            return HTMLResponse("The web app is not built. Run npm run build in web/.", status_code=409)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    @app.api_route("/{name}", methods=["GET", "HEAD"])
    def asset(name: str):
        if name not in ASSETS or not (root / name).is_file():
            return HTMLResponse("Not found", status_code=404)
        return FileResponse(root / name, media_type=ASSETS[name], headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
