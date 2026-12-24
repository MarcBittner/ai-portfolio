"""Serves the built page and a health check. The planner runs in the browser, so no visitor data reaches this process."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

DIST = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

app = FastAPI(title="Commissioning Gate Release", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    # Script and style names change with their content; the page that names them must not be kept.
    response.headers["cache-control"] = "max-age=31536000, immutable" if (
        request.url.path.startswith("/assets/") and response.status_code == 200) else "no-cache"
    # The page may talk to nothing but its own origin, which is what the privacy line promises.
    response.headers["content-security-policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'")
    response.headers["x-content-type-options"] = "nosniff"
    return response


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
