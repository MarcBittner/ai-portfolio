"""Serves the page, judges a run log and words the note. Nothing a visitor sends is kept."""
import os
import threading
from functools import cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import note
from .judge import Checks, Settings, judge
from .parse import BadInput, read_cases, read_runs

MAX_BODY = 2_500_000
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                               "img-src 'self' data:; connect-src 'self'; form-action 'none'; base-uri 'none'; "
                               "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


class Ask(BaseModel):
    runs: str | None = None
    cases: str = ""
    settings: Settings = Field(default_factory=Settings)
    checks: Checks = Field(default_factory=Checks)
    fix: tuple[str, str] | None = None


SAMPLE = Path(__file__).parent / "sample"
UPKEEP = {"Keyword rules": 300, "Trained classifier": 700, "Single model call": 500, "Agent with tools": 1800}
# Big pasted logs are judged two at a time, so a few visitors cannot use up the memory together.
_turns = threading.BoundedSemaphore(2)


@cache
def sample() -> tuple[str, str]:
    return (SAMPLE / "runs.csv").read_text(), (SAMPLE / "cases.csv").read_text()


def answer(ask: Ask) -> dict:
    with _turns:
        texts = sample() if ask.runs is None else (ask.runs, ask.cases)
        runs, cases = read_runs(texts[0]), read_cases(texts[1])
        out = judge(runs, cases, ask.settings, ask.checks, ask.fix)
        first = out if not any(ask.checks.model_dump().values()) and not ask.fix else judge(runs, cases, ask.settings, Checks())
    live = [a for a in first["approaches"] if not a["empty"]]
    raw = max(live, key=lambda a: a["right"], default=None)
    return out | {"headline": note.headline(out), "raw": {a["name"]: a["right"] for a in live},
                  "raw_best": raw and {"name": raw["name"], "right": raw["right"]}}


class BodyLimit:
    """Counts what really arrives, because a length header can be missing or wrong."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        chunks, size, more = [], 0, True
        while more and size <= MAX_BODY:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            chunks.append(message.get("body", b""))
            size += len(chunks[-1])
            more = message.get("more_body", False)
        if size > MAX_BODY:
            says = "These files are too large together. The page takes up to 2.5 MB."
            return await JSONResponse({"detail": says}, 413)(scope, receive, send)
        sent = False

        async def again():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": b"".join(chunks), "more_body": False}

        return await self.app(scope, again, send)


def create_app(web: Path) -> FastAPI:
    app = FastAPI(title="Real gain or noise", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(BodyLimit)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        answer = await call_next(request)
        answer.headers.update(HEADERS)
        path = request.url.path
        hashed = path.startswith("/assets/") and answer.status_code == 200
        answer.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if hashed else
            "private, no-store" if path.startswith("/api/") else "no-cache")
        return answer

    @app.exception_handler(RequestValidationError)
    async def unreadable(request: Request, e: RequestValidationError):
        first = e.errors()[0]
        where = ".".join(str(x) for x in first["loc"][1:]) or "the request"
        return JSONResponse({"detail": f"{where}: {first['msg']}"[:300]}, 422)

    @app.exception_handler(BadInput)
    async def bad_file(request: Request, e: BadInput):
        return JSONResponse({"detail": str(e)}, 422)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/sample")
    def sample_files() -> dict:
        runs, cases = sample()
        return {"runs": runs, "cases": cases, "settings": Settings(upkeep=UPKEEP).model_dump()}

    @app.post("/api/judge")
    def advise(ask: Ask) -> dict:
        return answer(ask)

    @app.post("/api/note")
    def write(ask: Ask) -> dict:
        r = answer(ask.model_copy(update={"fix": None}))  # a best case is not a result, so no note may tell it as one
        return note.write(note.facts(r, r["raw_best"]))

    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    else:
        @app.get("/")
        def not_built() -> JSONResponse:
            return JSONResponse({"detail": "The page is not built yet. Run npm run build in web."}, 404)
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist")))
