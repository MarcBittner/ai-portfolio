"""Serves the page and the check. Code that a reader sends is compared in memory and never run or stored."""
import os
import re
from datetime import date
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from . import judge, memo, sample

MAX_BODY = 3_000_000
MAX_CODE = 250_000  # characters a side
DATES = r"^\s*$|^\s*(\d{1,6}\s*-\s*\d{1,6}\s+)?\d{4}-\d{2}-\d{2}(\s*;\s*\d{1,6}\s*-\s*\d{1,6}\s+\d{4}-\d{2}-\d{2})*\s*;?\s*$"
ONE_AT_A_TIME = Lock()  # two large checks together would need more memory than the container has
app = FastAPI(title="Code copying exhibit check", docs_url=None, redoc_url=None, openapi_url=None)
PLACES = {"ours": "files on our side", "theirs": "files on the accused side", "public": "public sources", "entries": "entries"}
Name = Annotated[str, StringConstraints(min_length=1, max_length=200)]


def real_dates(text):
    """Is every date in the text a day of the calendar?"""
    try:
        return all(date.fromisoformat(d) for d in re.findall(r"\d{4}-\d{2}-\d{2}", text))
    except ValueError:
        return False


class File(BaseModel):
    name: Name
    text: str
    dates: Annotated[str, StringConstraints(max_length=4000)] = ""

    @field_validator("dates")
    @classmethod
    def readable(cls, v, info):
        if not re.match(DATES, v) or not real_dates(v):
            raise ValueError(f"The dates of {info.data.get('name', 'this file')} must look like 2021-03-01 or "
                             "1-40 2021-03-01; 41-60 2022-01-10")
        return v


class Public(File):
    kind: Annotated[str, StringConstraints(max_length=40)] = "open source"
    source: Annotated[str, StringConstraints(max_length=300)] = ""
    on: bool = True


class Cite(BaseModel):
    file: Name
    lines: Annotated[list[Annotated[int, Field(ge=1, le=1_000_000)]], Field(min_length=2, max_length=2)]

    @model_validator(mode="after")
    def in_order(self):
        if self.lines[0] > self.lines[1]:
            raise ValueError(f"In {self.file} the first line must not be after the last line")
        return self


class Entry(BaseModel):
    id: Annotated[str, StringConstraints(min_length=1, max_length=12)]
    what: Annotated[str, StringConstraints(max_length=600)] = ""
    ours: Cite
    theirs: Cite
    call: Literal["copied", "public", "before", "thin", "nothing"]
    reason: Annotated[str, StringConstraints(max_length=600)] = ""


class Matter(BaseModel):
    language: Literal["java", "csharp", "cpp", "javascript", "python", "sql"]
    access: str = ""
    min_run: Annotated[int, Field(ge=12, le=200)] = 25
    marks_needed: Annotated[int, Field(ge=1, le=6)] = 2
    whose: Literal["ours", "other"] = "ours"
    ours: Annotated[list[File], Field(max_length=60)]
    theirs: Annotated[list[File], Field(max_length=60)]
    public: Annotated[list[Public], Field(max_length=60)] = []
    entries: Annotated[list[Entry], Field(max_length=100)] = []

    @field_validator("access")
    @classmethod
    def a_day(cls, v):
        if not re.fullmatch(r"(\d{4}-\d{2}-\d{2})?", v) or not real_dates(v):
            raise ValueError("The day of the first access must be a real date with a year of four digits")
        return v

    @model_validator(mode="after")
    def sizes_and_names(self):
        for label, files in (("our side", self.ours), ("the accused side", self.theirs), ("the public sources", self.public)):
            if sum(len(f.text) for f in files) > MAX_CODE:
                raise ValueError(f"There is too much code on {label}. The limit is {MAX_CODE:,} characters a side")
            names = [f.name for f in files]
            if len(set(names)) < len(names):
                twice = next(n for n in names if names.count(n) > 1)
                raise ValueError(f"There are two files called {twice} on {label}")
        return self


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    e = exc.errors()[0]
    if e["type"] == "value_error":
        return JSONResponse({"detail": e["msg"].removeprefix("Value error, ") + "."}, 422)
    side = PLACES.get(e["loc"][1]) if len(e["loc"]) > 1 else None
    if e["type"] == "too_long" and side:
        return JSONResponse({"detail": f"There are too many {side}. The limit is {e['ctx']['max_length']}."}, 422)
    if e["type"] == "string_too_long" and side:
        what = f"file name {side.removeprefix('files ')}" if e["loc"][-1] == "name" and side.startswith("files") else f"text in the {side}"
        return JSONResponse({"detail": f"A {what} is too long. The limit is {e['ctx']['max_length']} characters."}, 422)
    where = " ".join(str(x + 1) if isinstance(x, int) else str(x) for x in e["loc"] if x != "body")
    return JSONResponse({"detail": f"{where}: {e['msg']}".strip(": ")}, 422)


@app.exception_handler(judge.TooMuch)
async def too_much(_: Request, exc: judge.TooMuch):
    return JSONResponse({"detail": f"One side has more than {judge.MOST_TOKENS:,} names, numbers and signs. Compare smaller parts."}, 413)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must state its length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is too much code at once. Compare smaller parts."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return sample.matter()


def checked(m: Matter):
    d = m.model_dump()
    with ONE_AT_A_TIME:
        return d, memo.describe(d, judge.check(d))


@app.post("/api/check")
def post_check(m: Matter):
    return checked(m)[1]


@app.post("/api/memo")
def post_memo(m: Matter):
    return {"text": memo.write(*checked(m))}


@app.api_route("/api/{rest:path}", methods=["GET", "POST"], include_in_schema=False)
def no_such(rest: str):
    return JSONResponse({"detail": "There is nothing at this address."}, 404)


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))


@app.get("/{path:path}", include_in_schema=False)
def page(path: str):
    try:
        f = (DIST / path).resolve()
        found = bool(path) and f.is_relative_to(DIST.resolve()) and f.is_file()
    except (OSError, ValueError):  # a name too long or with a zero byte
        return JSONResponse({"detail": "There is no such page."}, 404)
    if found:
        lasting = path.startswith("assets/")
        return FileResponse(f, headers={"cache-control": "public, max-age=31536000, immutable" if lasting else "no-cache"})
    if "." in path.rsplit("/", 1)[-1]:
        return JSONResponse({"detail": "There is no such file."}, 404, headers={"cache-control": "private, no-store"})
    index = DIST / "index.html"
    if not index.is_file():
        return JSONResponse({"detail": "The page is not built. Run npm run build in web."}, 404)
    return FileResponse(index, headers={"cache-control": "no-cache"})
