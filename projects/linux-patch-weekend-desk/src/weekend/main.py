import json
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from . import desk
from .parse import InputError

STATIC = Path(__file__).parent / "static"
MAX_BODY = 6_000_000
ONE_AT_A_TIME = Lock()  # several large fleets at once do not fit in the memory of a small machine
TOO_BIG = "That is more than 6 MB of text. Split the fleet."
Text = Annotated[str, StringConstraints(max_length=MAX_BODY)]


class Question(BaseModel):
    evidence: Text = ""
    inventory: Text = ""
    advisories: Text = ""
    repository: Text = ""
    scan: Text = ""
    jobs: Text = ""
    today: str
    start: str
    next: str
    hours: float = Field(ge=1, le=72)
    decisions: dict[str, str] = {}
    after: list[Text] = Field(default=[], max_length=20)


class CountBody:
    """Stop reading a body that does not say its length and turns out too long."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        read = 0

        async def counted():
            nonlocal read
            message = await receive()
            read += len(message.get("body", b""))
            if read > MAX_BODY:
                raise HTTPException(413, TOO_BIG)
            return message

        await self.app(scope, counted, send)


app = FastAPI(title="Linux patch weekend desk")
app.add_middleware(CountBody)


@app.middleware("http")
async def guard(request: Request, call_next):
    size = request.headers.get("content-length", "")
    if size.isdigit() and int(size) > MAX_BODY:
        return JSONResponse({"detail": TOO_BIG}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api") else "no-cache"
    return response


@app.exception_handler(InputError)
async def bad_input(_: Request, e: InputError):
    return JSONResponse({"detail": str(e)}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return desk.sample()


@app.post("/api/plan")
def plan(q: Question):
    with ONE_AT_A_TIME:
        # Written directly: the framework would copy a large answer first.
        text = json.dumps(desk.answer(q.model_dump()), default=datetime.isoformat, separators=(",", ":"))
    return Response(text, media_type="application/json")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/", StaticFiles(directory=STATIC))
