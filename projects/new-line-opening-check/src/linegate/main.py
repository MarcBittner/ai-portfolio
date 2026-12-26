"""Serves the built page. The site description stays in the visitor's browser and never comes here."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

app = FastAPI(title="New line opening check", docs_url=None, redoc_url=None, openapi_url=None)
DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
# connect-src 'none': the browser itself refuses to send a site description anywhere.
POLICY = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
          "connect-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'")


def missing():
    return JSONResponse({"detail": "There is nothing at this address."}, 404, headers={"cache-control": "private, no-store"})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/assets/{name}", include_in_schema=False)
def asset(name: str):
    try:
        known = name in {f.name for f in (DIST / "assets").iterdir()}
    except OSError:
        known = False
    if not known:
        return missing()
    return FileResponse(DIST / "assets" / name, headers={"cache-control": "public, max-age=31536000, immutable"})


@app.get("/", include_in_schema=False)
def page():
    if not (DIST / "index.html").is_file():
        return JSONResponse({"detail": "The page is not built. Run npm run build in web."}, 404)
    return FileResponse(DIST / "index.html", headers={"cache-control": "no-cache", "content-security-policy": POLICY})


@app.get("/{path:path}", include_in_schema=False)
def other(path: str):
    return missing()
