import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from . import check, fixes, reader, starter
from .model import Strict, Work
from .script import MAX_LINES, ScriptError, parse

app = FastAPI(title="Instruction or lock")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 250_000


class Ask(Strict):
    work: Work
    id: str = Field(max_length=12)


class Sentence(Strict):
    script: str = Field(max_length=80_000)
    text: str = Field(min_length=3, max_length=200)


@app.exception_handler(RequestValidationError)
def not_valid(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    where = " ".join(str(x + 1) if isinstance(x, int) else str(x) for x in first["loc"] if x not in ("body", "work"))
    return JSONResponse({"detail": f"{where}: {first['msg'].removeprefix('Value error, ')}."}, 422)


@app.exception_handler(ScriptError)
@app.exception_handler(reader.NotRead)
def not_read(_: Request, e: ValueError) -> JSONResponse:
    return JSONResponse({"detail": f"{str(e).rstrip('.')}."}, 422)


@app.middleware("http")
async def small_bodies(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY or "transfer-encoding" in request.headers):
        return JSONResponse({"detail": f"That is more than this page accepts: {MAX_LINES} lines or 80,000 characters."}, 413)
    return await call_next(request)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> Work:
    return starter.work()


@app.post("/api/check")
def post_check(work: Work) -> dict:
    return {**check.run(work), "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/repairs")
def post_repairs(ask: Ask) -> list[dict]:
    return fixes.find(ask.work, ask.id)


@app.post("/api/read")
def post_read(s: Sentence, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return reader.read(s.text.strip(), parse(s.script), visitor)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
