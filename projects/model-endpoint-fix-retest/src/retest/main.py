"""HTTP API. Each request carries its own settings and table, so visitors never meet and a restart loses nothing."""
import os
import threading
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as AnyHTTPException

from . import note
from .assess import Bar, Fix, assess
from .systems import BadTable, pasted, sample

MAX_BODY = 1_000_000
app = FastAPI(title="Model endpoint fix retest", redoc_url=None)
BUSY = threading.Semaphore(1)


@app.middleware("http")
async def size_limit(request: Request, call_next):
    length = request.headers.get("content-length", "")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY):
        return JSONResponse({"error": "That is too large. At most 1 MB fits."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = ".".join(str(x) for x in first["loc"] if x != "body")
    return JSONResponse({"error": f"{where or 'Request'}: {first['msg']}"}, 422)


@app.exception_handler(AnyHTTPException)
async def refused(request: Request, e: AnyHTTPException):
    if e.status_code == 404 and "text/html" in request.headers.get("accept", ""):
        return HTMLResponse('<!doctype html><title>Not found</title><p>There is no page at this address. <a href="/">Open the retest</a></p>', 404)
    return JSONResponse({"error": e.detail}, e.status_code)


class Ask(BaseModel):
    system: Literal["loans", "stays", "own"] = "loans"
    table: str = Field("", max_length=900_000)
    kind: Literal["line", "forest"] = "line"  # for an own table; the samples have theirs
    fix: Fix = Fix()
    bar: Bar = Bar()
    customers: list[Annotated[int, Field(ge=1, le=1_000_000)]] = Field([12, 40, 85, 160, 420], min_length=1, max_length=50)


def _run(q: Ask) -> dict:
    with BUSY:
        s = pasted(q.table, q.kind) if q.system == "own" else sample(q.system)
        return assess(s, q.fix, q.bar, q.customers)


@lru_cache(64)
def _run_sample(body: str) -> dict:
    return _run(Ask.model_validate_json(body))


def _result(q: Ask) -> dict:
    """Results for the samples are remembered. A visitor's own table is not."""
    if q.system != "own":
        return _run_sample(q.model_copy(update={"table": "", "kind": "line"}).model_dump_json())
    try:
        return _run(q)
    except BadTable as e:
        raise HTTPException(422, str(e)) from e


@app.get("/health")
async def health():
    return {"ok": True}


@app.post("/api/retest")
def retest(q: Ask):
    return _result(q)


@app.post("/api/note")
def retest_note(q: Ask):
    return note.write(_result(q))


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
