"""Serves the built page. The whole plan is worked out in the reader's browser; nothing is sent here."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
DOWNLOADS = (".csv", ".xlsx", ".pdf", ".zip", ".png")

app = FastAPI(title="Platform run and change planner", docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(HTTPException)
async def lost(request: Request, error: HTTPException):
    path = request.url.path
    page = path != "/" and "." not in path.rsplit("/", 1)[-1] and not path.startswith("/assets")
    if error.status_code == 404 and request.method == "GET" and page:
        return RedirectResponse("/")
    return JSONResponse({"error": "There is nothing at this address."}, error.status_code, error.headers)


@app.middleware("http")
async def freshness(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path.endswith(DOWNLOADS):
        response.headers["Cache-Control"] = "private, no-store"
    elif not path.startswith("/assets"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/health")
def health():
    return {"ok": True}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
