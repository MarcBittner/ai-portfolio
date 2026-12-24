"""Stateless API: the browser holds the work and sends it with every request."""

from __future__ import annotations

import os
import re
import threading
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from . import word
from .report import SolutionMismatch, analyse, redline, release_note
from .sample import RELEASES, TODAY, sample_state, solution_zip, version
from .solution import MAX_TEXT, UnreadableFile, open_solution, solution_version

MAX_BODY = 9_000_000
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
# One check of the largest input takes most of the memory this container is given.
TURN = threading.Semaphore(1)


class VersionIn(BaseModel):
    label: str = Field(min_length=1, max_length=40)
    approved_on: date
    files: dict[str, str] = Field(max_length=400)
    notice: str = Field("", max_length=20_000)


class DocumentIn(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(max_length=150_000)
    original: str = Field("", max_length=150_000)


class Approval(BaseModel):
    text_hash: str = Field(max_length=64)
    version: str = Field(max_length=40)


Note = Annotated[str, Field(min_length=8, max_length=500)]


class State(BaseModel):
    versions: list[VersionIn] = Field(min_length=2, max_length=5)
    documents: list[DocumentIn] = Field(max_length=30)
    as_of: date
    standard: float = Field(95, ge=0, le=100)
    rulings: list[str] = Field(default_factory=list, max_length=200)
    signoffs: dict[str, Note] = Field(default_factory=dict, max_length=2000)
    approvals: dict[str, Approval] = Field(default_factory=dict, max_length=30)

    @field_validator("versions")
    @classmethod
    def _labels(cls, value: list[VersionIn]) -> list[VersionIn]:
        if len({v.label for v in value}) < len(value):
            raise ValueError("two versions have the same label")
        if any(a.approved_on > b.approved_on for a, b in zip(value, value[1:], strict=False)):
            raise ValueError("a later version was approved before an earlier one")
        return value

    @model_validator(mode="after")
    def _sizes(self) -> State:
        if any(sum(map(len, v.files.values())) > MAX_TEXT for v in self.versions):
            raise ValueError("a version holds more than 1 MB of source text")
        if sum(len(d.text) for d in self.documents) > 600_000:
            raise ValueError("the guides together hold more than 600,000 characters")
        if len({d.id for d in self.documents}) < len(self.documents):
            raise ValueError("two guides have the same id")
        return self

    def plain(self) -> dict:
        return self.model_dump(mode="json")


class OneDocument(BaseModel):
    state: State
    document_id: str


class SizeLimit:
    """Refuse a body over the limit, also when it is sent without a length."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        length = dict(scope["headers"]).get(b"content-length", b"0")
        too_big = JSONResponse({"detail": "Too large. The limit is 9 MB."}, 413)
        if not length.isdigit() or int(length) > MAX_BODY:
            return await too_big(scope, receive, send)
        seen = 0

        async def limited():
            nonlocal seen
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > MAX_BODY:
                raise HTTPException(413, "Too large. The limit is 9 MB.")
            return message

        return await self.app(scope, limited, send)


app = FastAPI(title="stale-guide-finder")
app.add_middleware(SizeLimit)


@app.exception_handler(UnreadableFile)
@app.exception_handler(SolutionMismatch)
async def _refused(_, exc: ValueError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, 422)


@app.exception_handler(RequestValidationError)
async def _invalid(_, exc: RequestValidationError) -> JSONResponse:
    # The default answer echoes the whole input back, guides and source files included.
    first = exc.errors()[0]
    message = first["msg"].removeprefix("Value error, ")
    where = " ".join(str(p) for p in first["loc"][1:] if p != "state")
    text = message[:1].upper() + message[1:]
    if first["type"] != "value_error":
        text = f"{where}: {message}" if where else text
    return JSONResponse({"detail": text.rstrip(".") + "."}, 422)


def run(state: State) -> dict:
    with TURN:
        return analyse(state.plain())


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return sample_state("1.8")


@app.get("/api/sample/hotfix")
def get_hotfix() -> dict:
    return {"version": version("1.8.1"), "as_of": TODAY["1.8.1"]}


@app.get("/api/sample/solution-{label}.zip")
def get_solution(label: str) -> Response:
    if label not in RELEASES:
        raise HTTPException(404, "No such version.")
    return _file(solution_zip(label), f"PurchaseRequests-{label}.zip", "application/zip")


@app.get("/api/sample/requester-guide.docx")
def get_guide() -> Response:
    doc = next(d for d in sample_state("1.8")["documents"] if d["id"] == "requester-guide")
    lines = [("equal", x, [("equal", x)]) for x in doc["text"].split("\n")]
    return _file(word.write_docx(doc["title"], lines, TODAY["1.8"]), "requester-guide.docx", DOCX)


@app.post("/api/solution")
def post_solution(file: UploadFile) -> dict:
    data = file.file.read()
    with TURN:
        files = open_solution(file.filename or "file", data)
        return {"files": files, "version": solution_version(data)}


@app.post("/api/document")
def post_document(file: UploadFile) -> dict:
    name = file.filename or "Guide"
    data = file.file.read()
    if data[:2] == b"PK":
        with TURN:
            text = word.read_docx(name, data)
    elif name.lower().endswith((".md", ".txt")):
        text = data.decode("utf-8", "replace").lstrip("\ufeff").replace("\r\n", "\n")
    else:
        raise HTTPException(422, f"{name}: expected a Word .docx, .md or .txt file.")
    if not text.strip():
        raise HTTPException(422, f"{name}: no text found.")
    if len(text) > 150_000:
        raise HTTPException(422, f"{name}: more than 150,000 characters.")
    title = re.search(r"^# (.+)$", text, re.M)
    title = title.group(1).strip() if title else re.sub(r"\.\w+$", "", name)
    return {"title": title[:200], "text": text}


@app.post("/api/check")
def post_check(state: State) -> dict:
    return run(state)


@app.post("/api/approve")
def post_approve(body: OneDocument) -> dict:
    result = run(body.state)
    doc = next((d for d in result["documents"] if d["id"] == body.document_id), None)
    if not doc:
        raise HTTPException(404, "No such guide.")
    if doc["blockers"]:
        raise HTTPException(409, "Not approved: " + "; ".join(
            b["text"] for b in doc["blockers"]) + ".")
    return {"text_hash": doc["text_hash"], "version": result["live"]}


@app.post("/api/redline")
def post_redline(body: OneDocument) -> Response:
    doc = next((d for d in body.state.documents if d.id == body.document_id), None)
    if not doc:
        raise HTTPException(404, "No such guide.")
    data = word.write_docx(doc.title, redline(doc.original or doc.text, doc.text),
                           body.state.as_of.isoformat())
    return _file(data, f"{re.sub(r'[^a-z0-9]+', '-', doc.title.lower()).strip('-') or 'guide'}"
                 "-tracked-changes.docx", DOCX)


@app.post("/api/release-note")
def post_note(state: State) -> dict:
    return {"text": release_note(state.plain(), run(state))}


@app.post("/api/release-note.docx")
def post_note_docx(state: State) -> Response:
    text = release_note(state.plain(), run(state))
    lines = [("equal", x, [("equal", x)]) for x in text.split("\n")]
    return _file(word.write_docx("Release note", lines, state.as_of.isoformat()),
                 "release-note.docx", DOCX)


def _file(data: bytes, name: str, kind: str) -> Response:
    return Response(data, media_type=kind,
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
