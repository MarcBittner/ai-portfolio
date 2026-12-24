"""HTTP side. The server keeps nothing between requests: the browser sends the documents a visitor added."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import model
from .answer import Settings, ask
from .check import run
from .documents import BadDocument, Document, new_amendment, parse, sample_documents
from .golden import GOLDEN
from .wording import governing

app = FastAPI(title="Plan wording release gate")
PAGE = Path(__file__).parent / "static" / "index.html"
MAX_ADDED = 10
MAX_ADDED_CHARS = 100_000


class Build(BaseModel):
    wording: Literal["any", "latest", "in_force"] = "latest"
    cut: Literal["words", "section"] = "words"
    unsure: Literal["answer", "person"] = "answer"

    def settings(self) -> Settings:
        return Settings(self.wording, self.cut, self.unsure)


class Confirmed(BaseModel):
    value: str = Field(min_length=1, max_length=120)
    condition: str = Field(default="", max_length=200)
    basis: str = Field(max_length=300)


class RunRequest(BaseModel):
    settings: Build = Build()
    compare_to: Build | None = None
    documents: list[str] = []
    confirmed: dict[str, Confirmed] = {}
    right_share: int = Field(default=90, ge=0, le=100)
    misquotes: int = Field(default=0, ge=0, le=30)


class DocumentRequest(BaseModel):
    text: str
    documents: list[str] = []


class AskRequest(BaseModel):
    settings: Build = Build()
    documents: list[str] = []
    group: str
    option: str
    date: str
    question: str
    visitor: str = Field(default="", max_length=64)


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


def library(added: Sequence[str]) -> list[Document]:
    if len(added) > MAX_ADDED or sum(map(len, added)) > MAX_ADDED_CHARS:
        raise Refused(f"At most {MAX_ADDED} added documents with {MAX_ADDED_CHARS:,} characters together.")
    docs = list(sample_documents())
    for text in added:
        doc = parse(text)
        if any(d.name == doc.name for d in docs):
            raise Refused(f'"{doc.name}" is already in the library.')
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
    stale = [t["id"] for t in GOLDEN if not t["silent"] for key in [t["basis"].split(" | ")[1]]
             if governing(before, t["group"], t["option"], t["date"], key).unit
             is not governing(after, t["group"], t["option"], t["date"], key).unit
             and governing(after, t["group"], t["option"], t["date"], key).unit in (None, *doc.units)]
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
