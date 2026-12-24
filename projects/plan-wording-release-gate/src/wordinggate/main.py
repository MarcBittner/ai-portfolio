"""HTTP side. The server keeps nothing between requests: the browser sends the documents a visitor added."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import AfterValidator, BaseModel, Field

from . import model
from .answer import Settings, ask
from .check import run, wording_behind
from .documents import BadDocument, Document, new_amendment, parse, sample_documents
from .golden import GOLDEN

app = FastAPI(title="Plan wording release gate")
PAGE = Path(__file__).parent / "static" / "index.html"
MAX_ADDED = 10
MAX_ADDED_CHARS = 100_000
MAX_BODY = 1_000_000


# Half of a cut emoji cannot be sent back as UTF-8.
Text = Annotated[str, AfterValidator(lambda s: s.encode("utf-8", "replace").decode())]


class Build(BaseModel):
    wording: Literal["any", "latest", "in_force"] = "latest"
    cut: Literal["words", "section"] = "words"
    unsure: Literal["answer", "person"] = "answer"

    def settings(self) -> Settings:
        return Settings(self.wording, self.cut, self.unsure)


class Confirmed(BaseModel):
    value: Text = Field(min_length=1, max_length=120)
    condition: Text = Field(default="", max_length=200)
    basis: Text = Field(max_length=300)


class RunRequest(BaseModel):
    settings: Build = Build()
    compare_to: Build | None = None
    documents: list[Text] = []
    confirmed: dict[str, Confirmed] = {}
    right_share: int = Field(default=90, ge=0, le=100)
    misquotes: int = Field(default=0, ge=0, le=30)


class DocumentRequest(BaseModel):
    text: Text
    documents: list[Text] = []


class AskRequest(BaseModel):
    settings: Build = Build()
    documents: list[Text] = []
    group: Text
    option: Text
    date: str
    question: Text
    visitor: Text = Field(default="", max_length=64)


class Refused(ValueError):
    pass


@app.exception_handler(Refused)
@app.exception_handler(BadDocument)
def refused(_: Request, e: ValueError) -> JSONResponse:
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    where = ".".join(str(x) for x in first["loc"][1:]) or "request"
    return JSONResponse({"error": f"{where}: {first['msg']}."}, 422)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "The request does not state its size."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "The text is too large. Send at most 100,000 characters."}, 413)
    return await call_next(request)


def fits(doc: Document, docs: Sequence[Document]) -> None:
    """Refuse an amendment that a typing error would turn into one that changes nothing."""
    plans = [d for d in docs if d.group == doc.group and d.kind == "plan document"]
    if not plans:
        raise Refused(f'There is no plan document for the group "{doc.group}". Check the name, or add its plan document first.')
    known = {o for d in plans for o in d.options}
    if wrong := [o for o in doc.options if o not in known]:
        raise Refused(f'{doc.group} has no plan option "{wrong[0]}". It has {" and ".join(sorted(known))}.')
    for u in doc.units:
        if (missing := set(doc.options or known) - set(u.cells)) and (odd := set(u.cells) - known):
            raise Refused(f'Section {u.key.split("/")[0]}: the column "{sorted(odd)[0]}" is no plan option, '
                          f'and {" and ".join(sorted(missing))} has no column.')


def library(added: Sequence[str]) -> list[Document]:
    if len(added) > MAX_ADDED or sum(map(len, added)) > MAX_ADDED_CHARS:
        raise Refused(f"At most {MAX_ADDED} added documents with {MAX_ADDED_CHARS:,} characters together.")
    docs = list(sample_documents())
    for text in added:
        doc = parse(text)
        if any(d.name == doc.name for d in docs):
            raise Refused(f'"{doc.name}" is already in the library.')
        if doc.kind == "amendment":
            fits(doc, docs)
        docs.append(doc)
    return docs


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE, headers={"cache-control": "no-cache"})


@app.get("/app.js")
def script() -> FileResponse:
    return FileResponse(PAGE.with_name("app.js"), media_type="text/javascript", headers={"cache-control": "no-cache"})


@app.get("/api/sample")
def sample() -> dict:
    return {"documents": [describe(d) for d in sample_documents()], "new_amendment": new_amendment(), "model": model.configured()}


def describe(d: Document) -> dict:
    return {"name": d.name, "group": d.group, "kind": d.kind, "options": d.options, "adopted": d.adopted,
            "effective": d.effective,
            "units": [{"section": u.key.split("/")[0], "heading": u.heading, "label": u.label,
                       "text": "; ".join(f"{o}: {v}" for o, v in u.cells.items()) or u.text} for u in d.units]}


@app.post("/api/document")
def check_document(r: DocumentRequest) -> dict:
    before = library(r.documents)
    after = library([*r.documents, r.text])
    doc = after[-1]
    stale = [t["id"] for t in GOLDEN if t["group"] == doc.group and wording_behind(before, t) is not wording_behind(after, t)]
    back = (date.fromisoformat(doc.adopted) - date.fromisoformat(doc.effective)).days
    known = {u.key for d in before if d.group == doc.group for u in d.units}
    return {**describe(doc), "stale": stale, "days_back": max(back, 0),
            "new_sections": [u.label or f"{u.key} {u.heading}" for u in doc.units if u.key not in known]}


@app.post("/api/run")
def run_check(r: RunRequest) -> dict:
    return run(library(r.documents), GOLDEN, r.settings.settings(), r.compare_to.settings() if r.compare_to else None,
               {k: v.model_dump() for k, v in r.confirmed.items()}, r.right_share, r.misquotes)


@app.post("/api/ask")
def ask_question(r: AskRequest) -> dict:
    question = r.question.strip()
    if not question or len(question) > 500:
        raise Refused("Write a question of 1 to 500 characters.")
    try:
        day = date.fromisoformat(r.date).isoformat()
    except ValueError:
        raise Refused("The date of service is not a date. Choose one, for example 2026-05-12.") from None
    docs = library(r.documents)
    options = {o for d in docs if d.group == r.group for o in d.options}
    if r.option not in options:
        raise Refused(f"There is no plan option {r.option[:40]} for {r.group[:80]}." if options
                      else f"There is no document for {r.group[:80]}.")
    a = ask(docs, r.group, r.option, day, question, r.settings.settings(),
            chat=model.gateway if model.configured() else None, visitor=r.visitor)
    if not a["handed_over"] and not a["source_note"]:
        a["source_note"] = "No model address is set."
    return a
