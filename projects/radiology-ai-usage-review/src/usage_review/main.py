"""Serves the built page and passes one request on to a language model. Study logs never come here."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .note import Facts, write

MAX_BODY = 20_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

app = FastAPI(title="Radiology AI usage review")
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send the length of the body"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "Only the figures for one note are accepted here"}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    return JSONResponse({"detail": f"{'.'.join(str(p) for p in first['loc'][1:])}: {first['msg']}"}, 422)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/api/note")
async def note(facts: Facts) -> dict:
    return await write(facts)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
