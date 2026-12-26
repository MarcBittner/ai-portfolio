"""Serves the page, plans the review week and runs the known-bug test. Keeps nothing that a visitor sends."""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import reviewer
from .desk import answer
from .sample import SAMPLE, SAMPLE_SETTINGS
from .tables import COLUMNS, read

MAX_BODY = 500_000
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                               "img-src 'self' data:; connect-src 'self'; form-action 'none'; base-uri 'none'; "
                               "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
# One thread for all plans: the solver keeps memory for each thread that calls it, and the container has 256 MB.
_solver = ThreadPoolExecutor(1)


class Tables(BaseModel):
    areas: str
    changes: str
    people: str
    reviews: str
    tests: str


class Week(BaseModel):
    tables: Tables
    today: date
    version: str = Field(min_length=1, max_length=40)
    limit: float = Field(ge=0, le=100, allow_inf_nan=False)
    hours: dict[str, Annotated[float, Field(ge=0, le=60, allow_inf_nan=False)]] = Field(default={}, max_length=15)
    stand_in: bool = False  # the fixed rules took the known-bug test in the agent's place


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
            return await JSONResponse({"detail": "These tables are too large. Together they may have 500 KB."}, 413)(scope, receive, send)
        sent = False

        async def again():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": b"".join(chunks), "more_body": False}

        return await self.app(scope, again, send)


def create_app(web: Path) -> FastAPI:
    app = FastAPI(title="Agent review hours desk", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(BodyLimit)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        reply = await call_next(request)
        reply.headers.update(HEADERS)
        path = request.url.path
        hashed = path.startswith("/assets/") and reply.status_code == 200
        reply.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if hashed else
            "private, no-store" if path.startswith("/api/") else "no-cache")
        return reply

    @app.exception_handler(RequestValidationError)
    async def unreadable(request: Request, e: RequestValidationError):
        first = e.errors()[0]
        where = ".".join(str(x) for x in first["loc"][1:]) or "the request"
        return JSONResponse({"detail": f"{where}: {first['msg']}"[:300]}, 422)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/sample")
    def sample() -> dict:
        return {**SAMPLE_SETTINGS, "tables": SAMPLE, "columns": COLUMNS}

    @app.post("/api/plan")
    def plan(week: Week):
        desk, faults = read(week.tables.model_dump())
        if faults:
            return JSONResponse({"detail": "Some lines cannot be used.", "faults": faults}, 422)
        return _solver.submit(answer, desk, week.today, week.version.strip(), week.limit, week.hours, week.stand_in).result()

    @app.post("/api/known-bug-test")
    def known_bug_test() -> dict:
        return reviewer.run()

    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    else:
        @app.get("/")
        def not_built() -> JSONResponse:
            return JSONResponse({"detail": "The page is not built yet. Run npm run build in web."}, 404)
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist")))
