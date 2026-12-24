import json
from collections.abc import Callable
from datetime import date
from pathlib import Path
from threading import BoundedSemaphore
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from . import sample
from .estate import BadExport, Estate, load
from .memo import Refused, sign
from .planner import advise
from .register import Register

MAX_BYTES = 6_000_000
# A large export takes seconds of CPU. Two at a time keeps the page and /health answering for everyone else.
SLOTS = BoundedSemaphore(2)
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Migration wave go/no-go", docs_url=None, redoc_url=None, openapi_url=None)


async def body_of(request: Request) -> Any:
    raw = bytearray()
    async for part in request.stream():
        raw += part
        if len(raw) > MAX_BYTES:
            raise HTTPException(413, "The export is over 6 MB. Export one wave at a time.")
    try:
        return json.loads(raw)
    except (ValueError, RecursionError):
        raise HTTPException(422, "The request is not valid JSON.") from None


def inputs(body: Any) -> tuple[Estate, Register]:
    if not isinstance(body, dict):
        raise HTTPException(422, "Send an object with export and register.")
    try:
        register = Register.model_validate(body.get("register"))
    except ValidationError as e:
        first = e.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        raise HTTPException(422, f"Register: {where + ': ' if where else ''}{first['msg'].removeprefix('Value error, ')}") from None
    export = body.get("export")
    try:
        return load(json.loads(sample.export_text(export)) if isinstance(export, str) else export), register
    except KeyError:
        raise HTTPException(404, "There is no sample export with that name.") from None
    except BadExport as e:
        raise HTTPException(422, str(e)) from None


def answer(work: Callable[[Estate, Register], dict], body: Any) -> dict:
    estate, register = inputs(body)
    with SLOTS:
        return work(estate, register)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    today = date.today()
    return {"register": sample.register(today), "stages": sample.STAGES, "blank": sample.blank(today)}


@app.get("/api/exports/{name}.json")
def get_export(name: str) -> Response:
    try:
        text = sample.export_text(name)
    except KeyError:
        raise HTTPException(404, "There is no sample export with that name.") from None
    return Response(text, media_type="application/json", headers={"Content-Disposition": f'attachment; filename="{name}.json"'})


@app.post("/api/advise")
async def post_advise(request: Request) -> dict:
    body = await body_of(request)
    return await run_in_threadpool(answer, advise, body)


@app.post("/api/sign")
async def post_sign(request: Request) -> Any:
    body = await body_of(request)
    try:
        return await run_in_threadpool(answer, sign, body)
    except Refused as e:
        return JSONResponse({"detail": str(e)}, 409)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
