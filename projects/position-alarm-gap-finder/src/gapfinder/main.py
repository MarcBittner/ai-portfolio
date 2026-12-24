"""Serves the built page and the compiled filter. Every calculation runs in the visitor's browser."""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def revalidate(request, call_next):
    # The page and the filter must come from the same build, so browsers ask each time and get a short 304.
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


app.mount("/", StaticFiles(directory=WEB, html=True, check_dir=False))
