from __future__ import annotations

import datetime as dt
import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .reader import Reading, Task, read

MAX_BODY = 100_000

app = FastAPI(title="Last decision day desk", docs_url=None, redoc_url=None, openapi_url=None)


class Update(BaseModel):
    text: Annotated[str, Field(min_length=1, max_length=4000)]
    today: dt.date
    tasks: Annotated[list[Task], Field(min_length=1, max_length=120)]


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request has no length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "This update is too long."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def explain(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(x) for x in first["loc"][1:])
    return JSONResponse({"detail": f"{where}: {first['msg']}" if where else first["msg"]}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/read")
def post_read(u: Update) -> Reading:
    return read(u.text, u.tasks, u.today.isoformat())


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="web")
