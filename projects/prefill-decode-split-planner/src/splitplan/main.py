"""Serves the built page. All calculation happens in the visitor's browser."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="Prefill and decode split planner", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.middleware("http")
async def cache(request: Request, call_next):
    """File names under /assets carry a hash; the page itself must be asked for again."""
    response = await call_next(request)
    hashed = request.url.path.startswith("/assets/") and response.status_code == 200
    response.headers["cache-control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
    return response


web = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
app.mount("/", StaticFiles(directory=web, html=True, check_dir=False), name="web")
