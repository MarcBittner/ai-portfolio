import os
import threading
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import draft

MAX_BODY = 200_000
DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "dist"))
Line = Annotated[str, Field(max_length=1500)]

app = FastAPI(title="Apex agent action check", docs_url=None, redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1000)
slots = threading.BoundedSemaphore(3)


class DraftRequest(BaseModel):
    source: str = Field(min_length=1, max_length=20_000)
    api_version: int = Field(ge=40, le=99)
    failures: list[Line] = Field(max_length=30)
    facts: list[Line] = Field(max_length=60)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or not 0 < int(size) <= MAX_BODY):
        return JSONResponse({"detail": "The request is empty or too large."}, status_code=413)
    response = await call_next(request)
    if not request.url.path.startswith("/api"):
        response.headers["cache-control"] = "no-cache"
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/draft")
def make_draft(body: DraftRequest) -> dict:
    """Answers 200 either way: without a model the browser falls back to its own rules and says so."""
    if not slots.acquire(blocking=False):
        return {"reply": None, "reason": "The model is busy with other visitors"}
    try:
        reply, label = draft.ask(draft.prompt(body.source, body.api_version, body.failures, body.facts))
        return {"reply": reply, "model": label}
    except draft.Unavailable as e:
        return {"reply": None, "reason": str(e)}
    finally:
        slots.release()


LOST = """<!doctype html><html lang="en"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>No such page</title><body style="font-family:system-ui;margin:2rem"><h1>There is no page here</h1>
<p><a href="/">Open the Apex agent action check</a></p></body></html>"""


@app.exception_handler(404)
async def lost(request: Request, _error: Exception):
    if request.url.path.startswith("/api"):
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    return HTMLResponse(LOST, status_code=404)


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))
