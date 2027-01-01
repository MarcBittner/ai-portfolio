"""The web service. It keeps nothing: every request carries the files it is about."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from .check import FILE_NAMES, analyse
from .errors import InputError
from .fixes import apply
from .sample import FILES

MAX_BYTES = 3_000_000
app = FastAPI(title="Server move check", docs_url=None, redoc_url=None, openapi_url=None)


class Files(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sheet: str
    plan: str
    connections: str = ""
    webconfig: str = ""
    hosts: str = ""
    tasks: str = ""
    scripts: str = ""


class CheckRequest(BaseModel):
    files: Files


class FixRequest(CheckRequest):
    finding: str


assert set(Files.model_fields) == set(FILE_NAMES)


def refuse(status: int, message: str, file: str | None = None, line: int | None = None) -> JSONResponse:
    return JSONResponse({"message": message, "file": file, "line": line}, status)


@app.exception_handler(HTTPException)
async def no_such_page(request: Request, error: HTTPException):
    if request.url.path.startswith("/api"):
        return refuse(error.status_code, "There is nothing at this address.")
    return HTMLResponse('<!doctype html><html lang="en"><meta name="viewport" content="width=device-width">'
                        '<title>No such page</title><link rel="stylesheet" href="/style.css"><main><h1>There is no page '
                        'at this address</h1><p><a href="/">Open the server move check</a></p></main></html>',
                        error.status_code)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api") else "no-cache"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


async def read(request: Request, model):
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BYTES:
            return refuse(413, "The files are larger than 3 MB. Keep each connection line once, or paste fewer days.")
    try:
        parsed = model.model_validate_json(bytes(body))
    except ValidationError:
        return refuse(422, "The request does not have the expected form. Reload the page.")
    return parsed


async def answer(work, *args):
    try:
        return await run_in_threadpool(work, *args)
    except InputError as error:
        return refuse(422, error.message, error.file, error.line)
    except LookupError:
        return refuse(409, "This point is already settled. Check again to see what is left.")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/sample")
async def sample():
    return {"files": FILES, "result": await run_in_threadpool(analyse, FILES)}


@app.post("/api/check")
async def check(request: Request):
    body = await read(request, CheckRequest)
    return body if isinstance(body, JSONResponse) else await answer(analyse, body.files.model_dump())


def fix_and_check(files: dict, finding: str) -> dict:
    changed, fix = apply(files, finding)
    return {"files": changed, "change": fix, "result": analyse(changed)}


@app.post("/api/fix")
async def fix(request: Request):
    body = await read(request, FixRequest)
    return body if isinstance(body, JSONResponse) else await answer(fix_and_check, body.files.model_dump(), body.finding)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True))
