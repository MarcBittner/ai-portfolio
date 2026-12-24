"""The web app. It keeps nothing a visitor sends: each request carries its own files."""

from __future__ import annotations

from pathlib import Path
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, Field

from . import desk, view
from .errors import ReadError
from .estate import Estate, read_estate, with_reviewer
from .fixes import propose
from .model import GATES, Clock
from .verdict import judge, read

HERE = Path(__file__).parent
MOST_CHARACTERS = 60_000
MOST_BYTES = 1_500_000
MOST_FILES = 20

Text = Annotated[str, Field(max_length=MOST_CHARACTERS), AfterValidator(lambda text: text.replace("\r\n", "\n"))]
Name = Annotated[str, Field(min_length=1, max_length=60, pattern=r"^[\w][\w. -]*$")]
drilling = BoundedSemaphore(2)
app = FastAPI(title="Pipeline gate enforcement desk")


class DrillRequest(BaseModel):
    files: dict[Name, Text] = Field(min_length=1, max_length=MOST_FILES)
    estate: Text
    hours: dict[str, Annotated[float, Field(ge=0, le=200, allow_inf_nan=False)]] = Field({}, max_length=12)

    def read(self) -> Estate:
        found = _estate(self.estate)
        for person in found.team:
            person.hours = self.hours.get(person.who, person.hours)
        return found


class FixRequest(BaseModel):
    name: Name
    text: Text
    estate: Text
    gate: str


class ReviewerRequest(BaseModel):
    estate: Text
    name: Name
    environment: Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[\w./-]+$")]


class PatchRequest(BaseModel):
    estate: Text
    before: dict[Name, Text] = Field(max_length=MOST_FILES)
    after: dict[Name, Text] = Field(max_length=MOST_FILES)


def _estate(text: str) -> Estate:
    try:
        return read_estate(text)
    except ReadError as error:
        raise HTTPException(422, _say("estate.yaml", error)) from error


def _say(name: str, error: ReadError) -> str:
    return f"{name}{f', line {error.line}' if error.line else ''}: {error}"


@app.exception_handler(ReadError)
def unreadable(_: Request, error: ReadError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, 422)


@app.exception_handler(RequestValidationError)
def wrong_request(_: Request, error: RequestValidationError) -> JSONResponse:
    """Without the input, which the default answer would send back whole."""
    problems = [f"{'.'.join(str(p) for p in e['loc'][1:]) or 'request'}: {e['msg']}" for e in error.errors()[:3]]
    return JSONResponse({"detail": ". ".join(problems)}, 422)


@app.middleware("http")
async def limit_size(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"detail": "The request has no Content-Length."}, 411)
        if int(length) > MOST_BYTES:
            return JSONResponse({"detail": f"At most {MOST_FILES} files of {MOST_CHARACTERS:,} characters."}, 413)
    return await call_next(request)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    estate = (HERE / "sample" / "estate.yaml").read_text()
    found = {f.name.split(".")[0]: f.read_text() for f in (HERE / "sample").iterdir() if f.name != "estate.yaml"}
    return {"files": {name: found[name] for name in read_estate(estate).pipelines}, "estate": estate}


@app.post("/api/drill")
def drill(request: DrillRequest) -> dict:
    estate = request.read()
    with drilling:
        return view.board(desk.drill(request.files, estate))


@app.post("/api/fix")
def fix(request: FixRequest) -> dict:
    if request.gate not in GATES:
        raise HTTPException(422, f"There is no gate `{request.gate}`.")
    estate = _estate(request.estate)
    known = estate.known(request.name)
    try:
        with drilling:
            clock = Clock()
            found = propose(request.text, request.gate, known, clock)
            if found.text is None:
                raise HTTPException(409, found.reason)
            after = judge(read(found.text, **known), clock)
    except ReadError as error:
        raise HTTPException(422, _say(request.name, error)) from error
    path = estate.facts(request.name).path
    return {
        "text": found.text,
        "edits": found.edits,
        "diff": desk.patch(request.name, path, request.text, found.text),
        "cell": view.cell(after[request.gate]),
        "also": [GATES[g] for g, c in after.items() if g != request.gate and c.status == "holds"],
    }


@app.post("/api/reviewer")
def reviewer(request: ReviewerRequest) -> dict:
    return {"estate": with_reviewer(request.estate, request.name, request.environment)}


@app.post("/api/patch")
def patch(request: PatchRequest) -> dict:
    estate = _estate(request.estate)
    parts = [desk.patch(n, estate.facts(n).path, request.before.get(n, ""), text) for n, text in request.after.items()]
    return {"patches": {n: p for n, p in zip(request.after, parts, strict=True) if p}}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


app.mount("/", StaticFiles(directory=HERE / "static"), name="static")
