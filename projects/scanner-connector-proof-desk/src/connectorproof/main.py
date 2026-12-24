import asyncio
import json
import os
import threading
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import engine, handover, prove, sample
from .propose import propose

MAX_BODY = 6_000_000
# A parsed export needs many times its size. Beyond this many bytes at once, a request waits for its turn.
ROOM = 8_000_000
WAIT_SECONDS = 25
# Small values cost the most memory for each byte, so they are counted before the file is read.
MAX_VALUES = 300_000
one_at_a_time = threading.Lock()
NO_STORE = {"Cache-Control": "private, no-store"}


class Coverage(BaseModel):
    at: str = Field(max_length=200)
    name: str = Field(max_length=200)
    status: str | None = Field(default=None, max_length=200)
    done: list[str] = Field(default_factory=list, max_length=50)


class Spec(BaseModel):
    findings_at: str = Field(max_length=200)
    fields: dict[str, str | None] = Field(max_length=20)
    severity_map: dict[str, str] = Field(max_length=200)
    key: list[str] = Field(max_length=12)
    coverage: Coverage | None = None
    missing: str
    mask_secrets: bool = False
    scanned_at: str | None = Field(default=None, max_length=200)

    def checked(self) -> dict:
        return engine.check_spec(self.model_dump())


class Exports(BaseModel):
    first: str
    second: str


class Case(Exports):
    spec: Spec


class One(BaseModel):
    first: str


def fault(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status, headers=NO_STORE)


def read(which: str, raw: str):
    if sum(raw.count(c) for c in ("{", "[", ",", "\n")) > MAX_VALUES:
        raise engine.BadInput(f"{which} export: it holds too many values. Cut both exports down to the same few targets.")
    try:
        return engine.read_export(raw)
    except engine.BadInput as e:
        raise engine.BadInput(f"{which} export: {e}") from None


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    in_work: list[int] = []

    @app.middleware("http")
    async def limit(request: Request, call_next):
        size = request.headers.get("content-length", "")
        if request.method == "POST" and not size.isdecimal():
            return fault(411, "The request does not say how large it is.")
        if size.isdecimal() and int(size) > MAX_BODY:
            return fault(413, "The two exports together are larger than 6 MB. Cut both down to the same few targets.")
        load = int(size) if size.isdecimal() else 0
        give_up = time.monotonic() + WAIT_SECONDS
        while in_work and load and sum(in_work) + load > ROOM:
            if time.monotonic() > give_up:
                return fault(503, "The desk is busy with other large exports. Try again in a minute.")
            await asyncio.sleep(0.05)
        in_work.append(load)
        try:
            response = await call_next(request)
        finally:
            in_work.remove(load)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "private, no-store"
        return response

    @app.exception_handler(engine.BadInput)
    async def bad_input(_: Request, e: engine.BadInput):
        return fault(422, str(e))

    @app.exception_handler(RequestValidationError)
    async def bad_request(_: Request, e: RequestValidationError):
        first = e.errors()[0]
        return fault(422, f"The request cannot be used: {'.'.join(str(x) for x in first['loc'][1:])} {first['msg'].lower()}.")

    @app.get("/health")
    def health():
        ready = (dist / "index.html").is_file()
        return JSONResponse({"status": "ok" if ready else "page not built"}, status_code=200 if ready else 409)

    @app.get("/api/sample")
    def get_sample():
        first, second = sample.build()
        return {"first": first, "second": second}

    @app.post("/api/propose")
    async def post_propose(body: One):
        def work():
            with one_at_a_time:
                doc = read("First", body.first)
            return propose(doc)

        return await run_in_threadpool(work)

    @app.post("/api/prove")
    async def post_prove(body: Case):
        def work():
            with one_at_a_time:
                return prove.prove(read("First", body.first), read("Second", body.second), body.spec.checked())

        return await run_in_threadpool(work)

    @app.post("/api/keys")
    async def post_keys(body: Case):
        def work():
            spec = body.spec.checked()
            with one_at_a_time:
                a = engine.records(read("First", body.first), spec)
                b = engine.records(read("Second", body.second), spec)
                if max(len(a), len(b)) > prove.MAX_FINDINGS:
                    raise engine.BadInput(f"The desk takes at most {prove.MAX_FINDINGS} findings in each export.")
                return {"keys": prove.better_keys(a, b, spec)}

        return await run_in_threadpool(work)

    @app.post("/api/handover")
    async def post_handover(body: Case):
        def work():
            spec = body.spec.checked()
            with one_at_a_time:
                result = prove.prove(read("First", body.first), read("Second", body.second), spec)
            return None if not result["ok"] else {"spec": json.dumps(spec, indent=1), "notes": handover.notes(spec, result)}

        done = await run_in_threadpool(work)
        return done or fault(409, "The connector does not pass yet, so there is nothing to hand over.")

    @app.get("/api/connector")
    def get_connector():
        body = Path(engine.__file__).read_text(encoding="utf-8")
        return PlainTextResponse(body, headers={**NO_STORE, "Content-Disposition": 'attachment; filename="connector.py"'})

    @app.get("/")
    def index():
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    app.mount("/assets", StaticFiles(directory=dist / "assets", check_dir=False), name="assets")

    @app.get("/{path:path}")
    def elsewhere(path: str):
        return fault(404, "There is nothing at this address.") if path.startswith(("api/", "assets/")) else RedirectResponse("/")

    return app


app = create_app(Path(os.environ.get("WEB_DIST", "web/dist")))
