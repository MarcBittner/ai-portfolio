"""Serves the built page. It takes no data: pasted SQL stays in the reader's browser."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, Response

HEADERS = {
    # connect-src 'self' and a server without a writing route: pasted SQL has nowhere to go.
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'; "
        "style-src 'self'; img-src 'self' data:; frame-ancestors 'self'; base-uri 'none'; form-action 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".wasm": "application/wasm", ".json": "application/json"}

NOT_FOUND = (
    '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
    '<title>No such page</title><h1>There is no such page</h1><p><a href="/">Go to the launch check</a></p></html>'
)


def create_app(dist: Path | None = None) -> FastAPI:
    dist = (dist or Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))).resolve()
    # A packed copy lies beside its original. An archive without one, such as an extension's .tar.gz, is a file of its own.
    files = {
        f.relative_to(dist).as_posix(): f
        for f in dist.rglob("*")
        if f.is_file() and not (f.suffix in {".br", ".gz"} and f.with_suffix("").is_file())
    }
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    @app.api_route("/health", methods=["GET", "HEAD"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.api_route("/{path:path}", methods=["GET", "HEAD"])
    def page(path: str, request: Request) -> Response:
        file = files.get(path or "index.html")
        if file is None:
            return HTMLResponse(NOT_FOUND, status_code=404)
        fixed = path.startswith("assets/")
        out = {"Cache-Control": "public, max-age=31536000, immutable" if fixed else "no-cache", "Vary": "Accept-Encoding"}
        accepted = {e.split(";")[0].strip() for e in request.headers.get("accept-encoding", "").split(",")}
        for name, ending in (("br", ".br"), ("gzip", ".gz")):
            packed = file.with_name(file.name + ending)
            if name in accepted and packed.is_file():
                return FileResponse(packed, media_type=TYPES.get(file.suffix), headers={**out, "Content-Encoding": name})
        return FileResponse(file, media_type=TYPES.get(file.suffix), headers=out)

    return app


app = create_app()
