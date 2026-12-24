"""HTTP layer. It keeps nothing between requests: the page sends the whole delivery each time."""

import os
import threading
from contextlib import asynccontextmanager
from functools import cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import desk, samples
from .sources import FILES, InputError

MAX_BODY = 3_000_000
# One check at a time keeps the small machine inside its memory; the others wait their turn.
_turn = threading.Lock()

Text = Annotated[str, Field(max_length=60_000)]
Csv = Annotated[str, Field(max_length=1_000_000)]
FileName = Literal["patients", "diagnoses", "treatments", "labs", "notes"]
Short = Annotated[str, Field(max_length=80)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Workspace(Strict):
    name: Short = ""
    agreement: Text
    terms: Text
    terraform: Text
    manifest: Text
    files: dict[FileName, Csv]


class Ask(Strict):
    workspace: Workspace
    choices: dict[Short, Short] = {}
    study: dict[Short, str | int | float | None] = {}
    lead: dict[Short, int] = {}
    decisions: Annotated[dict[Short, Short], Field(max_length=5000)] = {}


class Sign(Ask):
    finding: Short


class Files(Strict):
    files: dict[FileName, Csv]


@cache
def _sample_answer(slug: str) -> dict:
    """The untouched samples give the same answer to everyone, so it is worked out once. A visitor's text is not kept."""
    ws = next(s["workspace"] for s in samples.load() if s["id"] == slug)
    return desk.check(ws, {}, {}, {})


def _untouched(ws: dict, ask: Ask) -> str | None:
    if ask.choices or desk.Study.read(ask.study) != desk.Study() or desk.LEAD | ask.lead != desk.LEAD:
        return None
    return next((s["id"] for s in samples.load() if s["workspace"] == ws), None)


def _warm_up():
    for slug in samples.NAMES:
        with _turn:
            _sample_answer(slug)


@asynccontextmanager
async def _started(_: FastAPI):
    threading.Thread(target=_warm_up, daemon=True).start()
    yield


app = FastAPI(title="Hospital Data Release Desk", lifespan=_started, docs_url="/docs", redoc_url=None)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"where": "request", "message": "Content-Length is needed"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"where": "request", "message": "the files are over 3 MB together"}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(InputError)
async def input_error(_: Request, e: InputError):
    return JSONResponse({"where": e.where, "message": e.message}, 422)


@app.exception_handler(RequestValidationError)
async def shape_error(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    # The rejected value is left out: it may be patient data.
    last = str(first["loc"][-1])
    names = {"agreement": "agreement.md", "terms": "terms.yaml", "terraform": "main.tf", "manifest": "manifest.yaml"}
    where = names.get(last) or (f"{last}.csv" if last in FILES else
                                ".".join(str(p) for p in first["loc"] if p != "body").encode("ascii", "replace").decode())
    limit = first.get("ctx", {}).get("max_length")
    message = f"is too long; this demo stops at {limit} characters" if first["type"] == "string_too_long" else first["msg"]
    return JSONResponse({"where": where or "request", "message": message}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/samples")
def get_samples():
    return samples.load()


@app.post("/api/check")
def check(ask: Ask):
    ws = ask.workspace.model_dump()
    slug = _untouched(ws, ask)
    with _turn:
        return _sample_answer(slug) if slug else desk.check(ws, ask.choices, ask.study, ask.lead)


@app.post("/api/terraform")
def change_terraform(ask: Ask):
    with _turn:
        return desk.apply_terraform(ask.workspace.model_dump())


@app.post("/api/sign")
def sign(ask: Sign):
    with _turn:
        return desk.sign(ask.workspace.model_dump(), ask.choices, ask.finding)


@app.post("/api/release")
def release(ask: Ask):
    with _turn:
        result = desk.release(ask.workspace.model_dump(), ask.choices, ask.study, ask.lead, ask.decisions)
    return JSONResponse(result, 200 if result["status"] == "released" else 409)


@app.post("/api/manifest")
def manifest(given: Files):
    return {"manifest": desk.write_manifest(given.files)}


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True))
