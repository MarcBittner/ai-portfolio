"""Serves the built page. The session log is read and judged in the browser; nothing a visitor pastes arrives here."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

app = FastAPI(title="WiFi fix experiment desk", docs_url=None, redoc_url=None, openapi_url=None)
DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
NO_STORE = {"cache-control": "private, no-store"}


@app.api_route("/health", methods=["GET", "HEAD"])
def health():
    return {"status": "ok"}


@app.api_route("/{path:path}", methods=["GET", "HEAD"])
def page(path: str):
    try:
        f = (DIST / path).resolve()
        found = bool(path) and f.is_relative_to(DIST.resolve()) and f.is_file()
    except (OSError, ValueError):  # a name too long or with a zero byte
        return JSONResponse({"detail": "There is no such page."}, 404, headers=NO_STORE)
    if found:
        keep = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
        return FileResponse(f, headers={"cache-control": keep})
    if "." in path.rsplit("/", 1)[-1]:
        return JSONResponse({"detail": "There is no such file."}, 404, headers=NO_STORE)
    index = DIST / "index.html"
    if not index.is_file():
        return JSONResponse({"detail": "The page is not built. Run npm run build in web."}, 404, headers=NO_STORE)
    return FileResponse(index, headers={"cache-control": "no-cache"})
