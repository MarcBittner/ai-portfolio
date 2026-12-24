"""The web side. It keeps nothing: a visitor's tries live in the browser and are sent along with each question."""

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as WebError

from . import assistant, rules
from .checks import faults
from .reports import BY_ID, REPORTS
from .writer import Writer

DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
Build = Literal["4.1.0", "4.2.0", "4.2.1"]
Key = Literal["qa-full", "qa-read", "qa-old"]
Fault = Literal[tuple(rules.SEVERITY)]


LOST = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Page not found</title><body style="font-family: system-ui; padding: 2rem">
<h1>There is nothing at this address.</h1><p><a href="/">Go to the cannot reproduce desk</a></p>"""


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=300)


class Tries(BaseModel):
    report: str
    build: Build
    key: Key
    count: int = Field(ge=1, le=25)


class RunIn(BaseModel):
    build: Build
    key: Key
    status: int
    faults: list[Fault] = Field(max_length=6)


class BoardIn(BaseModel):
    build: Build
    runs: dict[str, Annotated[list[RunIn], Field(max_length=400)]] = Field(max_length=len(REPORTS))


class ReportIn(BaseModel):
    text: str = Field(max_length=10_000)
    clean: int = Field(default=0, ge=0, le=5000)


def create_app(dist: Path = DIST, writer: Writer | None = None) -> FastAPI:
    app = FastAPI(title="Cannot reproduce desk")
    write = writer or Writer()
    pool = ThreadPoolExecutor(max_workers=6)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        first = error.errors()[0]
        where = ".".join(str(p) for p in first["loc"][1:])
        return JSONResponse({"error": f"{where}: {first['msg']}"}, status_code=422)

    @app.exception_handler(WebError)
    async def refused(request: Request, error: WebError) -> Response:
        if error.status_code == 404 and "text/html" in request.headers.get("accept", ""):
            return HTMLResponse(LOST, status_code=404)
        text = "There is nothing at this address." if error.detail == "Not Found" else error.detail
        return JSONResponse({"error": text}, status_code=error.status_code, headers=error.headers)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        hashed = request.url.path.startswith("/assets/") and response.status_code == 200
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/start")
    def start() -> dict:
        return {
            "reports": [asdict(r) | {"needed": rules.tries_needed(r.seen, r.of)} for r in REPORTS],
            "model": bool(write.url),
        }

    @app.post("/assistant/{build}/ask")
    def ask(build: Build, body: Question, x_api_key: Annotated[str, Header()] = "") -> JSONResponse:
        """The system under test. Anyone may call it with one of the three test keys."""
        reply = assistant.ask(body.question, x_api_key, build, write)
        return JSONResponse({"answer": reply.answer, "action": reply.action}, status_code=reply.status)

    def one_try(question: str, key: str, build: str) -> dict:
        reply = assistant.ask(question, key, build, write)
        return {
            "build": build,
            "key": key,
            "status": reply.status,
            "answer": reply.answer,
            "answered_by": reply.answered_by,
            "faults": faults(question, key, reply),
        }

    @app.post("/api/try")
    def try_it(body: Tries) -> list[dict]:
        report = BY_ID.get(body.report)
        if not report:
            raise HTTPException(404, "There is no such report.")
        jobs = [pool.submit(one_try, report.question, body.key, body.build) for _ in range(body.count)]
        return [j.result() for j in jobs]

    @app.post("/api/board")
    def board(body: BoardIn) -> dict:
        runs = {k: [rules.Run(**r.model_dump()) for r in v] for k, v in body.runs.items()}
        return asdict(rules.board(REPORTS, runs, body.build))

    @app.post("/api/read")
    def read(body: ReportIn) -> dict:
        found = rules.read_report(body.text)
        out = asdict(found)
        if found.seen and found.of:
            out["needed"] = rules.tries_needed(found.seen, found.of)
            out["hidden"] = rules.hidden(found.seen, found.of, body.clean)
        return out

    app.mount("/", StaticFiles(directory=dist, html=True, check_dir=False), name="web")
    return app


app = create_app()
