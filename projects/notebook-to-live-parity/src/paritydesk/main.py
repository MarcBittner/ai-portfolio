"""Serves the built page, the wasm engine and the sample files. All the work happens in the browser."""

import os
from enum import StrEnum
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[2]
WEB = Path(os.environ.get("WEB_DIST", ROOT / "web" / "dist"))


class Sample(StrEnum):
    headlines = "headlines"
    bars = "bars"
    model = "model"


app = FastAPI(title="Notebook to live parity")


@app.api_route("/health", methods=["GET", "HEAD"])
def health():
    return {"ok": True}


@app.api_route("/sample/{name}", methods=["GET", "HEAD"])
def sample(name: Sample):
    return FileResponse(
        ROOT / "data" / f"{name.value}.csv",
        media_type="text/csv; charset=utf-8",
        headers={"Cache-Control": "private, no-store"},
    )


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
else:

    @app.get("/")
    def not_built():
        return JSONResponse({"error": "The page is not built. Run npm run build in web/."}, status_code=409)
