"""HTTP face of the check. It keeps nothing: every request carries its own files."""
from __future__ import annotations

import json
import os
import threading
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import gate
from .files import MAX_BYTES, MAX_FILES, Problem
from .sample import change_files, main_files

MAX_BODY = 1_000_000


class CheckIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    files: dict[str, str]
    base: dict[str, str] | None = None
    traffic: int = Field(100, ge=10, le=300)


class Step(BaseModel):
    at: str = Field(max_length=8)
    fix: str = Field(max_length=20)


class LiveIn(CheckIn):
    steps: list[Step] = Field(min_length=1, max_length=gate.MAX_STEPS)


_first = threading.Lock()


@lru_cache(1)
def _sample_report() -> dict:
    return checked(change_files(), main_files(), 100)


def sample_report() -> dict:
    # The first visitor waits for the run that began at the start instead of starting a second one.
    with _first:
        return _sample_report()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # The first Terraform parse builds a grammar, which is slow; /health must not wait for it.
    threading.Thread(target=sample_report, daemon=True).start()
    yield


app = FastAPI(title="First bell connection gate", lifespan=lifespan)


def checked(files: dict[str, str], base: dict[str, str] | None, traffic: int) -> dict:
    report = gate.check(files, base, traffic)
    return report | {"comment": gate.comment(report)}


def limits(files: dict[str, str] | None) -> None:
    if files is None:
        return
    if len(files) > MAX_FILES:
        raise Problem(f"At most {MAX_FILES} files")
    if any(len(name) > 200 for name in files):
        raise Problem("A file name is over 200 characters")
    try:
        size = sum(len(t.encode()) + len(n.encode()) for n, t in files.items())
    except UnicodeEncodeError:
        raise Problem("A file holds characters that are not valid text") from None
    if size > MAX_BYTES:
        raise Problem(f"The files are over {MAX_BYTES // 1000} KB together")


async def body(request: Request, model: type[CheckIn]):
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            raise Problem("The request is over 1 MB")
    try:
        got = model.model_validate(json.loads(raw))
    except ValidationError as e:
        first = e.errors()[0]
        where = ".".join(str(x) for x in first["loc"])
        raise Problem(f"{where}: {first['msg']}".encode("ascii", "replace").decode()[:200]) from None
    except (ValueError, RecursionError):
        raise Problem("The request is not JSON") from None
    limits(got.files)
    limits(got.base)
    return got


@app.exception_handler(Problem)
async def refused(_: Request, e: Problem):
    return JSONResponse({"error": str(e)}, 422)


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/api/sample")
async def sample():
    return {"files": change_files(), "base": main_files()}


@app.post("/api/check")
async def check(request: Request):
    q = await body(request, CheckIn)
    if (q.files, q.base, q.traffic) == (change_files(), main_files(), 100):
        return await run_in_threadpool(sample_report)
    return await run_in_threadpool(checked, q.files, q.base, q.traffic)


@app.post("/api/live")
async def live(request: Request):
    q = await body(request, LiveIn)
    return await run_in_threadpool(gate.live, q.files, [(s.at, s.fix) for s in q.steps], q.base, q.traffic)


WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
