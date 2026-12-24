"""HTTP API. The server keeps nothing: every request carries the files, so visitors cannot disturb each other."""

from __future__ import annotations

import json
import threading
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from . import runbook
from .model import InputError
from .network import load
from .plan import Rehearsal
from .repair import repair
from .view import screen

HERE = Path(__file__).parent
MAX_BODY = 900_000
MAX_FILES = 34
# The rehearsal is pure CPU work; more at once would only make everybody wait longer.
_slots = threading.BoundedSemaphore(2)

app = FastAPI(title="Backup Path Rehearsal", docs_url="/docs", redoc_url=None)


class TooLarge(Exception):
    pass


def sample() -> dict[str, str]:
    return {f.name: f.read_text() for f in sorted((HERE / "sample").iterdir()) if f.is_file()}


@app.exception_handler(InputError)
async def _input_error(_: Request, e: InputError) -> JSONResponse:
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(runbook.NotReady)
async def _not_ready(_: Request, e: runbook.NotReady) -> JSONResponse:
    return JSONResponse({"error": str(e)}, 409)


@app.exception_handler(TooLarge)
async def _too_large(_: Request, __: TooLarge) -> JSONResponse:
    return JSONResponse({"error": f"the request is larger than {MAX_BODY // 1000} kB"}, 413)


async def _body(request: Request) -> tuple[dict[str, str], str | None]:
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            raise TooLarge
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        raise InputError("the request is not valid JSON") from None
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, dict) or not all(isinstance(v, str) for v in files.values()):
        raise InputError("send {\"files\": {name: text}, \"window\": id}")
    if len(files) > MAX_FILES:
        raise InputError(f"{len(files)} files; the limit is {MAX_FILES}")
    window = data.get("window")
    return files, window if isinstance(window, str) else None


async def _work(fn, *args):
    def run():
        with _slots:
            return fn(*args)

    return await run_in_threadpool(run)


def _known(files: dict[str, str], window: str | None) -> str:
    if not any(w.id == window for w in load(files).windows):
        raise InputError("that window is not in windows.yaml")
    return window or ""


def _rehearse(files, window) -> dict:
    return screen(Rehearsal(load(files)), window)


def _repair(files, window) -> dict:
    found = repair(files, _known(files, window))
    return {
        "fixes": [asdict(f) for f in found.fixes],
        "left": [{"service": s, "why": w} for s, w in found.left],
        "files": found.files,
        "after": screen(Rehearsal(load(found.files)), window)["windows"],
    }


def _runbook(files, window) -> dict:
    book = runbook.build(files, _known(files, window))
    return {**asdict(book), "text": runbook.as_text(book)}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return {"files": sample()}


@app.post("/api/rehearse")
async def post_rehearse(request: Request) -> dict:
    return await _work(_rehearse, *await _body(request))


@app.post("/api/repair")
async def post_repair(request: Request) -> dict:
    return await _work(_repair, *await _body(request))


@app.post("/api/runbook")
async def post_runbook(request: Request) -> dict:
    return await _work(_runbook, *await _body(request))


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
