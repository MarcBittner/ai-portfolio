"""Serves the built page. All decisions are made by the Go code in the visitor's browser."""

import os
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))

app = FastAPI(title="In-app QPS shaper", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def headers(request: Request, call_next):
    response: Response = await call_next(request)
    hashed = request.url.path.startswith("/assets/") and response.status_code == 200
    response.headers.setdefault("Cache-Control", "public, max-age=31536000, immutable" if hashed else "no-cache")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
    )
    return response


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/core.wasm")
def core(request: Request) -> Response:
    """Sends the copy compressed at build time, so that a visit costs this server no work."""
    packed = WEB / "core.wasm.gz"
    if packed.exists() and "gzip" in request.headers.get("accept-encoding", ""):
        headers = {"Content-Encoding": "gzip", "Vary": "Accept-Encoding"}
        return FileResponse(packed, media_type="application/wasm", headers=headers)
    plain = WEB / "core.wasm"
    if plain.exists():
        return FileResponse(plain, media_type="application/wasm", headers={"Vary": "Accept-Encoding"})
    return Response("The build has no core.wasm.", status_code=404, media_type="text/plain")


if WEB.is_dir():
    app.mount("/", GZipMiddleware(StaticFiles(directory=WEB, html=True), minimum_size=1000))
