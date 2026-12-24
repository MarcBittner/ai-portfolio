"""Serves the built page. The rehearsal itself runs in the visitor's browser."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, PlainTextResponse

PAGE_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self'; "
    "worker-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
# The worker runs the partner's script, so it may evaluate code but may not open a connection.
WORKER_POLICY = "default-src 'none'; script-src 'self' 'unsafe-eval'; connect-src 'none'"


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    root = dist.resolve()

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        worker = request.url.path.startswith("/assets/rehearse.worker")
        response.headers["Content-Security-Policy"] = WORKER_POLICY if worker else PAGE_POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.get("/health")
    def health():
        if not (root / "index.html").is_file():
            return PlainTextResponse("the page is not built", status_code=503)
        return {"status": "ok"}

    @app.api_route("/{path:path}", methods=["GET", "HEAD"])
    def page(path: str):
        file = (root / (path or "index.html")).resolve()
        if not file.is_relative_to(root) or not file.is_file():
            return PlainTextResponse("There is nothing at this address.", status_code=404)
        hashed = path.startswith("assets/")
        return FileResponse(
            file, headers={"Cache-Control": "public, max-age=31536000, immutable" if hashed else "no-cache"}
        )

    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist")))
