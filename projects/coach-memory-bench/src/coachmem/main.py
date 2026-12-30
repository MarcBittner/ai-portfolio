"""Serves the built page. All data and all queries stay in the visitor's browser."""
import mimetypes
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import Headers
from starlette.responses import FileResponse
from starlette.staticfiles import NotModifiedResponse

mimetypes.add_type("application/wasm", ".wasm")
DIST = Path(__file__).resolve().parents[2] / "web" / "dist"

app = FastAPI(title="Coach Memory Bench", docs_url=None, redoc_url=None)


@app.middleware("http")
async def cache_assets(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/assets/") and response.status_code == 200:
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


class Precompressed(StaticFiles):
    """Answers with the .br or .gz copy made at build time when the browser accepts it."""

    def file_response(self, full_path, stat_result, scope, status_code=200):
        headers = Headers(scope=scope)
        copies = [(name, f"{full_path}{end}") for name, end in (("br", ".br"), ("gzip", ".gz"))]
        copies = [(name, path) for name, path in copies if os.path.isfile(path)]
        if not copies:
            return super().file_response(full_path, stat_result, scope, status_code)
        accepted = set()
        for item in headers.get("accept-encoding", "").split(","):
            name, _, weight = item.replace(" ", "").lower().partition(";q=")
            if weight.strip("0.") or not weight:
                accepted.add(name)
        encoding, path = next((c for c in copies if c[0] in accepted), (None, str(full_path)))
        response = FileResponse(
            path,
            status_code=status_code,
            stat_result=os.stat(path),
            media_type=mimetypes.guess_type(full_path)[0] or "application/octet-stream",
        )
        response.headers["Vary"] = "Accept-Encoding"
        if encoding:
            response.headers["Content-Encoding"] = encoding
        if self.is_not_modified(response.headers, headers):
            return NotModifiedResponse(response.headers)
        return response


def web_files(directory: Path) -> StaticFiles:
    return Precompressed(directory=directory, html=True)


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


if DIST.is_dir():
    app.mount("/", web_files(DIST), name="web")
