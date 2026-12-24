"""HTTP layer. It keeps nothing: each request carries the notices and answers the visitor's browser holds."""
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import library
from .answers import Case, _no_model, ask, recheck, release_check
from .versions import PROGRAMS, NoticeError

app = FastAPI(title="Guidance in force desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
NoticeText = Field(max_length=20_000)
MAX_BODY = 2_000_000


@app.middleware("http")
async def limit_body(request: Request, call_next):
    """Refuse a request that is too large before reading it."""
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"detail": "The request does not state its length."}, 411)
        if int(length) > MAX_BODY:
            return JSONResponse({"detail": "This request is too large. Reset the sample data to start over."}, 413)
    return await call_next(request)


class Held(BaseModel):
    notices: list[str] = Field(default=[], max_length=20)


class NewNotice(Held):
    text: str = NoticeText


class Question(Held, Case):
    pass


class Given(BaseModel):
    id: int
    question: str = Field(max_length=20_000)
    program: str
    action_date: str
    application_date: str | None = None
    outcome: str = Field(max_length=40)
    section: str | None = Field(default=None, max_length=20)
    version_id: str | None = Field(default=None, max_length=80)
    written_by: str = Field(default="rules", max_length=20)
    read: list[str] = Field(default=[], max_length=10)


class Answers(Held):
    answers: list[Given] = Field(max_length=200)


@app.exception_handler(RequestValidationError)
async def plain_error(_, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    where = str(first["loc"][-1]) if first["loc"] else ""
    own = {"action_date": "Give the action date as a full date.",
           "application_date": "Give the application date as a full date.",
           "text": "The notice is longer than 20,000 characters.", "question": "The question is longer than 2,000 characters.",
           "notices": "At most 20 notices can be published. Reset the sample data to start over.",
           "answers": "At most 200 answers can be rechecked."}
    message = own.get(where, "This request is not complete.")
    if first["type"] == "value_error":
        message = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": message}, 422)


@app.exception_handler(NoticeError)
async def notice_error(_, e: NoticeError) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, 422)


def build(notices: list[str]) -> library.Library:
    if any(len(n) > 20_000 for n in notices):
        raise HTTPException(422, "A notice is longer than 20,000 characters.")
    return library.build(notices)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    lib = library.build([])

    def quoted(q, p, a, b, i):
        case = Case(question=q, program=p, action_date=a, application_date=b)
        return ask(lib, case, chat=_no_model) | {"id": i, "model_note": "", "model_called": False}

    given = [quoted(*g, i) for i, g in enumerate(library.GIVEN, 1)]
    c = library.CASES[0]
    first = quoted(c["question"], c["program"], c["action_date"], c["application_date"], 0)
    return {"programs": PROGRAMS, "cases": library.CASES, "next_notice": library.NEXT_NOTICE, "answers": given,
            "first": first, "documents": lib.documents, "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/ask")
def ask_one(q: Question) -> dict:
    return ask(build(q.notices), q)


@app.post("/api/notices")
def publish(n: NewNotice) -> dict:
    lib = build([*n.notices, n.text])
    source = lib.documents[-1]["source"]
    return {"source": source, "documents": lib.documents, "items": [
        {"section": v.section, "title": v.title, "programs": v.programs, "start": v.start, "until": v.until,
         "applies_by": v.applies_by, "rescinds": not v.text} for v in lib.versions if v.source == source]}


@app.post("/api/recheck")
def recheck_all(a: Answers) -> list[dict]:
    lib = build(a.notices)
    try:
        return [recheck(lib, g.model_dump()) for g in a.answers]
    except ValueError:
        raise HTTPException(422, "One of the saved answers cannot be read. Reset the sample data.") from None


@app.post("/api/release-check")
def release(h: Held) -> dict:
    return release_check(build(h.notices), library.RELEASE)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
