import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
# connect-src 'none' and form-action 'none': the browser itself refuses to send a visitor's staff data anywhere.
POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "connect-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'self'"
)

LOST = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Page not found</title><body style="font:16px/1.5 system-ui,sans-serif;margin:2rem">
<p>There is no page at this address.</p><p><a href="/">Open the first HRIS load desk</a></p>"""


def create_app(web: Path = WEB) -> FastAPI:
    app = FastAPI(title="First HRIS load desk", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        # Asset names carry a hash of their content. The page itself must be asked for again after a new release.
        fixed = request.url.path.startswith("/assets/") and response.status_code == 200
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if fixed else "no-cache"
        return response

    @app.exception_handler(404)
    async def lost(request: Request, exc: Exception) -> HTMLResponse:
        return HTMLResponse(LOST, status_code=404)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "page": (web / "index.html").is_file()}

    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app


app = create_app()
