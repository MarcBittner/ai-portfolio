import os
import threading
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from . import desk
from .load import InputError

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web/dist"))
MAX_BODY = 4_000_000
# One count at a time: large files side by side would need more memory than the container has.
COUNTING = threading.Lock()
Text = Annotated[str, StringConstraints(max_length=4_000_000)]
Measure = Literal["statin", "ras", "diabetes"]


class Files(BaseModel):
    claims: Text
    members: Text
    stays: Text = ""
    client: Text = ""
    today: str


class Question(Files):
    per_day: int = Field(4, ge=1, le=500)
    lead: int = Field(2, ge=0, le=30)
    goals: dict[Measure, Annotated[int, Field(ge=1, le=100)]] = {}


class Pick(Files):
    member: str
    measure: Measure
    off: list[Literal["overlap", "hospital", "reversal"]] = []
    skip: str = ""  # one fill to leave out, as `client.rows` names it


app = FastAPI(title="Refill last chance desk")


def too_big():
    return JSONResponse({"detail": "That is more than 4 MB. Split the files."}, 413)


@app.middleware("http")
async def guard(request: Request, call_next):
    size = request.headers.get("content-length", "")
    if size.isdigit() and int(size) > MAX_BODY:
        return too_big()
    if not size and request.method == "POST":
        body = b""
        async for part in request.stream():
            body += part
            if len(body) > MAX_BODY:
                return too_big()
        request._body = body  # the middleware hands this on to the route
    response = await call_next(request)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "private, no-store"
    elif not request.url.path.startswith("/assets"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.exception_handler(InputError)
async def bad_input(_: Request, e: InputError):
    return JSONResponse({"detail": str(e)}, 422)


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return desk.sample()


@app.post("/api/outreach")
def outreach(q: Question):
    with COUNTING:
        return JSONResponse(jsonable_encoder(desk.answer(q.model_dump())))


@app.post("/api/timeline")
def timeline(q: Pick):
    with COUNTING:
        return desk.timeline(q.model_dump(), q.member, q.measure, q.off, q.skip)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
