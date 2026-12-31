"""The web app. It keeps nothing a visitor sends: each request carries its own files."""

from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, Field

from . import gate, samples
from .errors import ReadError
from .gate import FILE_NAMES

HERE = Path(__file__).parent
MOST_CHARACTERS = 150_000
MOST_BYTES = 1_000_000

Text = Annotated[str, Field(max_length=MOST_CHARACTERS), AfterValidator(lambda text: text.replace("\r\n", "\n"))]
app = FastAPI(title="Recovery promise merge gate")


class Files(BaseModel):
    terraform: Text
    manifests: Text
    recovery: Text


@app.exception_handler(ReadError)
def unreadable(_: Request, error: ReadError) -> JSONResponse:
    return JSONResponse({"detail": str(error), "file": error.file, "line": error.line}, 422)


@app.exception_handler(RequestValidationError)
def wrong_request(_: Request, error: RequestValidationError) -> JSONResponse:
    """Without the input, which the default answer would send back whole."""
    problems = []
    for e in error.errors():
        where = ".".join(str(p) for p in e["loc"][1:]) or "request"
        long = e["type"] == "string_too_long" and where in FILE_NAMES
        said = f"at most {MOST_CHARACTERS:,} characters" if long else e["msg"]
        problems.append(f"{FILE_NAMES.get(where, where)}: {said}")
    return JSONResponse({"detail": ". ".join(problems)}, 422)


@app.middleware("http")
async def limit_size(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"detail": "The request has no Content-Length."}, 411)
        if int(length) > MOST_BYTES:
            return JSONResponse({"detail": f"At most {MOST_CHARACTERS:,} characters in each file."}, 413)
    return await call_next(request)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {"main": samples.MAIN, "merge_requests": samples.merge_requests()}


@app.post("/api/gate")
def check(files: Files) -> dict:
    return gate.compare(samples.MAIN, files.model_dump())


@app.post("/api/repair")
def repair(files: Files) -> dict:
    found = gate.repair(files.model_dump())
    if not found["added"]:
        raise HTTPException(409, "There is no ready-made change for this. It needs a person.")
    return found


@app.get("/")
def page() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
