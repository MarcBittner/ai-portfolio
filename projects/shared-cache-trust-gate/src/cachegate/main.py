"""The web service. It keeps nothing: each request carries both versions of the files."""

import os
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from . import gate
from .broker import inside
from .buildfile import BuildError, declare

MAX_BODY = 700_000
MAX_FILES = 60
MAX_TEXT = 256_000
IN_LINE = threading.BoundedSemaphore(3)  # full checks that fit in one time budget on half a processor, with room
DIST = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

Name = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class TreeIn(BaseModel):
    files: dict[Name, str] = Field(max_length=MAX_FILES)
    env: dict[Name, Annotated[str, StringConstraints(max_length=2000)]] = Field(default={}, max_length=30)

    def tree(self, label: str) -> gate.Tree:
        if sum(len(t.encode("utf-8", "replace")) for t in self.files.values()) > MAX_TEXT:
            raise Refused(422, f"{label} is larger than {MAX_TEXT // 1000} kB")
        for path, text in self.files.items():
            if inside(path) != path or "\0" in path:
                raise Refused(422, f"{label}: {path!r} is not a plain path inside the workspace")
            if any(path.startswith(other + "/") for other in self.files):
                raise Refused(422, f"{label}: {path!r} is inside something that is also a file")
            try:
                text.encode()
            except UnicodeEncodeError:
                raise Refused(422, f"{label}: {path} is not valid text") from None
        return gate.Tree(dict(self.files), dict(self.env))


class CheckIn(BaseModel):
    main: TreeIn
    change: TreeIn


class DeclareIn(BaseModel):
    build: str = Field(max_length=50_000)
    add: dict[Name, list[Annotated[list[Name], Field(min_length=2, max_length=2)]]] = Field(max_length=20)


class Refused(Exception):
    def __init__(self, status: int, says: str):
        self.status, self.says = status, says


app = FastAPI(title="Shared cache trust gate", docs_url=None, redoc_url=None)


@app.middleware("http")
async def limit_and_label(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send the length of the request."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": f"Too large. The limit is {MAX_TEXT // 1000} kB a side."}, 413)
    response = await call_next(request)
    if not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Refused)
async def refused(_: Request, error: Refused):
    return JSONResponse({"detail": error.says}, error.status)


@app.exception_handler(BuildError)
async def bad_build(_: Request, error: BuildError):
    return JSONResponse({"detail": str(error)}, 422)


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, error: RequestValidationError):
    first = error.errors()[0]
    place = " ".join(str(p) for p in first["loc"][1:])
    return JSONResponse({"detail": f"The request cannot be read: {place} {first['msg']}"[:300]}, 422)


@contextmanager
def turn():
    if not IN_LINE.acquire(blocking=False):
        raise Refused(429, "Several visitors are running builds right now. Try again in a few seconds.")
    try:
        yield
    finally:
        IN_LINE.release()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    main, change = gate.sample()
    return {"main": {"files": main.files, "env": main.env}, "change": {"files": change.files, "env": change.env}}


@app.post("/api/ordinary")
def post_ordinary(body: CheckIn):
    with turn():
        return gate.ordinary(body.main.tree("main"), body.change.tree("this change"))


@app.post("/api/check")
def post_check(body: CheckIn):
    with turn():
        return gate.check(body.main.tree("main"), body.change.tree("this change"))


@app.post("/api/declare")
def post_declare(body: DeclareIn):
    text = body.build
    for name, add in body.add.items():
        text = declare(text, name, add)
    return {"build": text}


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="page")
