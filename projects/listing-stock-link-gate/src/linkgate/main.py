import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .propose import NoProposal, ask

DIST = Path(os.environ.get("WEB_DIST") or Path(__file__).parents[2] / "web" / "dist")
CALLS_PER_HOUR = 120
MAX_BODY = 64_000  # bytes; forty items and a title take under 6,000


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient() as client:
        app.state.client, app.state.calls = client, []
        yield


app = FastAPI(title="Listing stock link gate", lifespan=lifespan)


class Item(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    name: str = Field(max_length=60)
    grams: float | None = None


class Ask(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    grams: float | None = Field(default=None, gt=0, lt=1e7)
    skus: list[Item] = Field(min_length=1, max_length=40)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    """Refuse a large body before it is read into memory."""
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "The request does not say how long it is."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "The request is too large."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, e: RequestValidationError):
    field = [x for x in e.errors()[0]["loc"] if isinstance(x, str)][-1]
    return JSONResponse({"error": f"The request is not complete: check {field}."}, 422)


@app.exception_handler(404)
def not_found(_: Request, e: Exception):
    return HTMLResponse('<!doctype html><title>Page not found</title><p>There is no page at this address. '
                        '<a href="/">Open the listing stock link gate</a></p>', 404)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/propose")
async def propose(body: Ask, request: Request):
    """A link from the model, or link null with the reason, so that the page can fall back to its rules."""
    calls, now = request.app.state.calls, time.monotonic()
    calls[:] = [t for t in calls if now - t < 3600]
    if len(calls) >= CALLS_PER_HOUR:
        return {"link": None, "reason": "The model has had its share of questions for this hour."}
    calls.append(now)
    try:
        link, label = await ask(body.title, body.grams, [s.model_dump() for s in body.skus], request.app.state.client)
    except NoProposal as e:
        return {"link": None, "reason": str(e)}
    return {"link": link, "source": label}


if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/")
    def page():
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
