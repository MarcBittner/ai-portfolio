"""Serves the page, works out what a pilot allows a firm to sign, and words the clause. Keeps nothing that a visitor sends."""
import os
import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import clause
from .desk import Unknown, answer
from .promise import Choice, Terms
from .sample import SAMPLE, SAMPLE_SETTINGS
from .tables import COLUMNS, read

MAX_BODY = 600_000
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                               "img-src 'self' data:; connect-src 'self'; form-action 'none'; base-uri 'none'; "
                               "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


RANGES = {
    "bar": "Promised right must be from 50 to 99%.",
    "person_hour": "Cost of a person's hour must be a number from 0 to 10,000.",
    "credit": "Credit for a missed month must be a number from 0 to 1,000,000,000.",
    "draft_design": "Design in the draft must have 1 to 60 letters.",
}
_working = threading.Semaphore(2)


class Tables(BaseModel):
    kinds: str
    log: str


class Pick(BaseModel):
    design: str | None = Field(default=None, max_length=60)
    threshold: float = Field(default=0, ge=0, le=1, allow_inf_nan=False)


class Proposal(BaseModel):
    tables: Tables
    bar: float = Field(ge=0.5, le=0.99, allow_inf_nan=False)
    person_hour: float = Field(ge=0, le=10_000, allow_inf_nan=False)
    credit: float = Field(ge=0, le=1e9, allow_inf_nan=False)
    draft_design: str = Field(min_length=1, max_length=60)
    forced: list[str] = Field(default=[], max_length=8)
    plan: dict[str, Pick] | None = Field(default=None, max_length=8)


class Edited(BaseModel):
    facts: clause.Facts
    text: str = Field(max_length=6_000)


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
            return await JSONResponse({"detail": "These tables are too large. Together they may have 600 KB."}, 413)(scope, receive, send)
        sent = False

        async def again():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": b"".join(chunks), "more_body": False}

        return await self.app(scope, again, send)


def create_app(web: Path) -> FastAPI:
    app = FastAPI(title="Pilot to contract desk", docs_url=None, redoc_url=None, openapi_url=None)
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
        if says := RANGES.get(str(first["loc"][-1])):
            return JSONResponse({"detail": says}, 422)
        where = ".".join(str(x) for x in first["loc"][1:]) or "the request"
        return JSONResponse({"detail": f"{where}: {first['msg']}"[:300]}, 422)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/sample")
    def sample() -> dict:
        return {**SAMPLE_SETTINGS, "tables": SAMPLE, "columns": COLUMNS}

    @app.post("/api/desk")
    def desk(p: Proposal):
        kinds, cases, faults = read(p.tables.kinds, p.tables.log)
        if faults:
            return JSONResponse({"detail": "Some lines cannot be used.", "faults": faults}, 422)
        by_hand = {name: Choice(x.design, x.threshold) for name, x in p.plan.items()} if p.plan else None
        try:
            with _working:
                return answer(kinds, cases, Terms(p.bar, p.person_hour, p.credit), p.draft_design, set(p.forced), by_hand)
        except Unknown as e:
            return JSONResponse({"detail": str(e)}, 422)

    @app.post("/api/clause")
    def write(facts: clause.Facts) -> dict:
        return clause.write(facts)

    @app.post("/api/check")
    def check(edited: Edited) -> dict:
        return {"checks": clause.check(edited.text, edited.facts)}

    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    else:
        @app.get("/")
        def not_built() -> JSONResponse:
            return JSONResponse({"detail": "The page is not built yet. Run npm run build in web."}, 404)
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist")))
