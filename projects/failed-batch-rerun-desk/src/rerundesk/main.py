"""Serves the built page. All reading, sorting and planning runs in the visitor's browser."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="Failed batch rerun desk", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"ok": True}


def serve(dist: Path):
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/")
    def page():
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})


if (built := Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))).is_dir():
    serve(built)


@app.get("/{path:path}")
def elsewhere(path: str):
    if not path or path.startswith("assets/") or "." in path.rsplit("/", 1)[-1]:
        return JSONResponse({"message": "There is nothing at this address."}, 404, {"Cache-Control": "private, no-store"})
    return RedirectResponse("/")
