"""HTTP API. The server keeps no visitor data: the browser sends the whole conversation with each call."""
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .agent import FLAG_TEXT, Flags, Scene, run
from .brief import Brief
from .checks import NOT_JUDGED, check
from .replay import replay

MAX_BODY = 100_000
Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=600)]
app = FastAPI(title="Video request replay desk")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Conversation(Strict):
    messages: list[Message] = Field(min_length=1, max_length=8)
    flags: Flags = Flags()


class Edited(Strict):
    asked: Brief
    scenes: list[Scene] = Field(min_length=1, max_length=20)


class Experiment(Strict):
    live: Flags = Flags()
    candidate: Flags
    count: int = Field(default=96, ge=6, le=240)


class LimitBody:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] == "POST":
            size = dict(scope["headers"]).get(b"content-length", b"")
            if not size.isdigit() or int(size) > MAX_BODY:
                status, text = (413, "That is too much text for one call.") if size.isdigit() else (411, "Send a length.")
                return await JSONResponse({"error": text}, status)(scope, receive, send)
        return await self.app(scope, receive, send)


app.add_middleware(LimitBody)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["x-content-type-options"] = "nosniff"
    response.headers["referrer-policy"] = "no-referrer"
    if request.url.path in ("/", "/index.html"):
        response.headers["cache-control"] = "no-cache"
        response.headers["content-security-policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
    return response


@app.exception_handler(RequestValidationError)
async def unreadable(_, exc):
    first = exc.errors()[0]
    where = ".".join(str(p) for p in first["loc"] if p != "body")
    return JSONResponse({"error": f"{where or 'input'}: {first['msg'].removeprefix('Value error, ')}"}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/flags")
def flags():
    return FLAG_TEXT


@app.post("/api/plan")
def plan(body: Conversation):
    done = run(body.messages, body.flags)
    return {**done, "checks": check(done["asked"], done["scenes"]), "not_judged": NOT_JUDGED}


@app.post("/api/check")
def recheck(body: Edited):
    return {"checks": check(body.asked, body.scenes)}


@app.post("/api/replay")
def experiment(body: Experiment):
    return replay(body.live, body.candidate, body.count)


DIST = Path(__file__).resolve().parents[2] / "web" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
