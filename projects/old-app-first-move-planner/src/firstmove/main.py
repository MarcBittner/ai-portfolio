"""Serves the page. The log is read and the plan is worked out in the browser; nothing is sent here."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

app = FastAPI(title="First move out of the old app", docs_url=None, redoc_url=None, openapi_url=None)
DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
POLICY = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
          "connect-src 'none'; form-action 'none'; base-uri 'none'")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/{path:path}", include_in_schema=False)
def page(path: str):
    try:
        f = (DIST / path).resolve()
        found = bool(path) and f.is_relative_to(DIST.resolve()) and f.is_file()
    except (OSError, ValueError):  # a name too long or with a zero byte
        return JSONResponse({"detail": "There is no such page."}, 404)
    if found and path != "index.html":
        lasting = path.startswith("assets/")
        return FileResponse(f, headers={"cache-control": "public, max-age=31536000, immutable" if lasting else "no-cache"})
    if "." in path.rsplit("/", 1)[-1] and path != "index.html":
        return JSONResponse({"detail": "There is no such file."}, 404, headers={"cache-control": "private, no-store"})
    index = DIST / "index.html"
    if not index.is_file():
        return JSONResponse({"detail": "The page is not built. Run npm run build in web."}, 404)
    # The page has no code that sends the log. This policy also makes the browser refuse fetch and similar calls.
    return FileResponse(index, headers={"cache-control": "no-cache", "content-security-policy": POLICY})
