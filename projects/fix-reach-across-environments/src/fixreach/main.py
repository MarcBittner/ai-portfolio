"""HTTP layer. It holds nothing: every request carries the files, so visitors cannot affect each other."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator

from fixreach import sample
from fixreach.engine import GateBlocked, evaluate, promote, run_plan, shortcut
from fixreach.workspace import WorkspaceError, load

MAX_CHARS = 2_000_000

app = FastAPI(title="Fix reach across environments")


class Files(BaseModel):
    files: dict[str, str]

    @field_validator("files")
    @classmethod
    def small_enough(cls, files):
        if len(files) > 200 or sum(len(k) + len(v) for k, v in files.items()) > MAX_CHARS:
            raise ValueError(f"at most 200 files and {MAX_CHARS:,} characters")
        return files


class Promotion(Files):
    service: str
    env: str


@app.middleware("http")
async def body_limit(request: Request, call_next):
    length = request.headers.get("content-length", "")
    if request.method == "POST" and (not length.isdigit() or int(length) > 2 * MAX_CHARS):
        return JSONResponse({"message": f"The files are too large. The limit is {MAX_CHARS:,} characters in total."}, 413)
    return await call_next(request)


@app.exception_handler(WorkspaceError)
async def bad_file(_: Request, exc: WorkspaceError):
    return JSONResponse({"message": str(exc), "file": exc.path}, 422)


@app.exception_handler(GateBlocked)
async def refused(_: Request, exc: GateBlocked):
    return JSONResponse({"message": f"The gate refused: {exc}."}, 409)


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, exc: RequestValidationError):
    return JSONResponse({"message": str(exc.errors()[0]["msg"]).removeprefix("Value error, ")}, 422)


def _result(state, steps):
    return {"files": state.files, "steps": steps, "report": evaluate(state)}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    files = sample.files()
    return {"files": files, "report": evaluate(load(files))}


@app.post("/api/evaluate")
def post_evaluate(body: Files):
    return evaluate(load(body.files))


@app.post("/api/shortcut")
def post_shortcut(body: Files):
    return _result(*shortcut(load(body.files)))


@app.post("/api/plan")
def post_plan(body: Files):
    return _result(*run_plan(load(body.files)))


@app.post("/api/promote")
def post_promote(body: Promotion):
    state, title = promote(load(body.files), body.service, body.env)
    return _result(state, [{"kind": "promote", "service": body.service, "env": body.env, "title": title}])


web = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
