"""Serves the built page. The calculation runs in the browser, so no plan is ever sent here."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="Team promise checker", docs_url=None, redoc_url=None, openapi_url=None)
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
