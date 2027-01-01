"""The web page and its API. Every request carries its whole question, so nothing a visitor sends is kept."""
import threading
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from . import model
from .explain import check
from .files import roll_files
from .read import InputError, read
from .roll import Rehearsal, smallest_fix

HERE = Path(__file__).parent
MAX_BODY = 8_000_000
PLANS = {"ami": "plan-ami.json", "replace": "plan-replace.json"}
Lever = Literal["add_pdb", "wait_isr", "serial", "one_node", "no_force", "fix_topics"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Params(Strict):
    stop_s: float = Field(45, ge=1, le=3600)
    start_s: float = Field(105, ge=1, le=7200)
    catchup_mbps: float = Field(125, ge=1, le=10_000)
    load_pct: float = Field(100, ge=1, le=500)
    delivery_timeout_s: float = Field(120, ge=1, le=3600)
    slo_pct: float = Field(99.9, ge=90, le=99.999)
    budget_used_pct: float = Field(0, ge=0, le=100)


class Own(Strict):
    plan: str
    cluster: str
    topics: str
    rates: str = ""


class Question(Strict):
    sample: Literal["ami", "replace"] | None = None
    own: Own | None = None
    levers: list[Lever] = Field([], max_length=6)
    params: Params = Params()

    @model_validator(mode="after")
    def one_source(self):
        if (self.sample is None) == (self.own is None):
            raise ValueError("Send either a sample name or your own files")
        return self

    def cluster(self) -> model.Cluster:
        return sample_cluster(self.sample) if self.sample else read(**self.own.model_dump())

    def settings(self) -> tuple[model.Params, frozenset[str]]:
        return model.Params(**self.params.model_dump()), frozenset(self.levers)


class BodyLimit:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        body = b""
        while True:
            message = await receive()
            body += message.get("body", b"")
            if len(body) > MAX_BODY:
                answer = _errors(413, [{"source": "request", "message": "The files are larger than 8 MB together."}])
                return await answer(scope, receive, send)
            if not message.get("more_body"):
                break
        sent = False

        async def replay() -> Message:
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return await self.app(scope, replay, send)


app = FastAPI(title="Kafka node roll check", docs_url=None, redoc_url=None)
app.add_middleware(BodyLimit)
busy = threading.Semaphore(2)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'self'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
    return response


def _errors(status: int, errors: list[dict]) -> JSONResponse:
    return JSONResponse({"errors": errors}, status_code=status)


@app.exception_handler(InputError)
def bad_files(_: Request, e: InputError):
    return _errors(422, e.errors)


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, e: RequestValidationError):
    found = [{"source": str(x["loc"][-1]) if x["loc"] else "request", "message": x["msg"].removeprefix("Value error, ")}
             for x in e.errors()]
    return _errors(422, found[:20])


@app.exception_handler(HTTPException)
def no_such_address(request: Request, e: HTTPException):
    if request.url.path.startswith("/api/"):
        return _errors(e.status_code, [{"source": "request", "message": "There is nothing to answer at this address."}])
    return HTMLResponse('<!doctype html><html lang="en"><meta name="viewport" content="width=device-width"><title>Page not found</title>'
                        '<link rel="stylesheet" href="/style.css"><main><h1>There is no page at this address</h1>'
                        '<p><a href="/">Open the Kafka node roll check</a></p></main></html>', e.status_code)


@lru_cache
def sample_texts(name: str) -> dict[str, str]:
    files = {"plan": PLANS[name], "cluster": "cluster.json", "topics": "topics.txt", "rates": "rates.json"}
    return {k: (HERE / "samples" / f).read_text() for k, f in files.items()}


@lru_cache
def sample_cluster(name: str) -> model.Cluster:
    return read(**sample_texts(name))


@lru_cache(maxsize=64)
def sample_check(name: str, params: model.Params, levers: frozenset[str]) -> dict:
    return check(sample_cluster(name), params, levers)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample/{name}")
def get_sample(name: str):
    if name not in PLANS:
        return _errors(404, [{"source": "sample", "message": "There is no sample with this name."}])
    return sample_texts(name)


@app.post("/api/check")
def post_check(q: Question):
    with busy:
        params, levers = q.settings()
        return sample_check(q.sample, params, levers) if q.sample else check(q.cluster(), params, levers)


@app.post("/api/fix")
def post_fix(q: Question):
    with busy:
        cluster = q.cluster()
        found = smallest_fix(cluster, q.settings()[0]) if cluster.moving else {"levers": [], "verdict": "go"}
        return found or {"levers": None, "verdict": "hold"}


@app.post("/api/files")
def post_files(q: Question):
    with busy:
        cluster, (params, levers) = q.cluster(), q.settings()
        if not cluster.moving:
            return _errors(409, [{"source": "files", "message": "No broker moves in this change, so there is nothing to write."}])
        if Rehearsal(cluster, params, levers).holds():
            return _errors(409, [{"source": "files", "message": "The check says HOLD. Files are written for a cleared roll only."}])
        return {"files": roll_files(cluster, params, levers)}


@app.get("/")
def page():
    return FileResponse(HERE / "web/index.html")


app.mount("/", StaticFiles(directory=HERE / "web"))
