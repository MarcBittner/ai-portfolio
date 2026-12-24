"""The web server. It keeps nothing: the browser sends the whole draft with every check."""

import os
import time
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from . import release, sample
from .evaluate import DEADLINE
from .hcl import HclError
from .plan import InputError
from .versions import BadVersion

MAX_BODY = 3_000_000
CHECK_SECONDS = 6
DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web/dist"))

Short = Annotated[str, StringConstraints(max_length=80)]
Name = Annotated[str, StringConstraints(max_length=80, min_length=1, pattern=r"^[\w .:/-]+$")]
Files = Annotated[dict[Name, Annotated[str, StringConstraints(max_length=100_000)]], Field(max_length=20)]


class WorkspaceIn(BaseModel):
    name: Name
    team: Short = ""
    main: str = Field(max_length=40_000)
    state: str = Field(max_length=1_500_000)


class Draft(BaseModel):
    module: Name = "module"
    current_version: Short
    version: Short
    current: Files
    candidate: Files
    workspaces: list[WorkspaceIn] = Field(max_length=25)


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        chunks, size, more = [], 0, True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            size += len(message.get("body", b""))
            if size > MAX_BODY:
                error = JSONResponse({"error": "This is more than 3 MB. Send fewer or smaller workspaces."}, 413)
                return await error(scope, receive, send)
            chunks.append(message.get("body", b""))
            more = message.get("more_body", False)
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": b"".join(chunks), "more_body": False}

        return await self.app(scope, replay, send)


app = FastAPI(title="Shared module release gate", docs_url="/docs", redoc_url=None)
app.add_middleware(BodyLimit)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    # The default answer repeats the input, and the input can hold a state file.
    first = e.errors()[0]
    where = ".".join(str(x) for x in first["loc"][1:])
    return JSONResponse({"error": f"{where}: {first['msg']}" if where else first["msg"]}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return sample.load()


@app.post("/api/check")
def post_check(draft: Draft):
    names = [w.name for w in draft.workspaces]
    if len(set(names)) != len(names):
        return JSONResponse({"error": "Two workspaces have the same name."}, 422)
    DEADLINE.set(time.monotonic() + CHECK_SECONDS)
    try:
        return release.check(draft.current, draft.candidate, draft.current_version, draft.version,
                             [w.model_dump() for w in draft.workspaces], draft.module)
    except HclError as e:
        return JSONResponse({"error": str(e), "file": e.file, "line": e.line}, 422)
    except (InputError, BadVersion) as e:
        return JSONResponse({"error": str(e)}, 422)


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))
