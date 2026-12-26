"""The web service. It keeps nothing: a visitor's files, corrections and settings come with each request."""
from __future__ import annotations

import asyncio
import threading
from contextlib import nullcontext
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import coder, intake, ledger, reader, sample

STATIC = Path(__file__).parent / "static"
MAX_BODY, LARGE_BODY, UPLOAD_SECONDS = 8_000_000, 1_000_000, 40
BINS = ("counted", "after_survey", "prompted", "ticked", "unread")
app = FastAPI(title="Interview beyond survey desk", docs_url=None, redoc_url=None)
_large = asyncio.Semaphore(1)  # a second large upload waits unread, or two would pass the memory limit


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Files(Strict):
    respondents: str
    survey: str
    turns: str


class ChangeIn(Strict):
    interview: str = Field(max_length=400)
    reason: str = Field(max_length=40)
    action: Literal["add", "remove", "prompted"]
    turn: int = 0


class Ask(Strict):
    files: Files | None = None
    codebook: str | None = Field(None, max_length=60_000)
    changes: list[ChangeIn] = Field(default_factory=list, max_length=500)
    floor: float = Field(ledger.PLANNED.floor, ge=0.01, le=0.5, allow_inf_nan=False)
    correct: bool = True
    topic: str = Field("", max_length=300)


class EvidenceAsk(Ask):
    reason: str = Field(max_length=40)
    bin: Literal["counted", "after_survey", "prompted", "ticked", "unread"] = "counted"
    index: int = Field(0, ge=0, le=1_000_000)


class ReadingAsk(Ask):
    interview: str = Field(max_length=400)


class GroupAsk(Ask):
    column: str = Field(max_length=200)


class Refused(Exception):
    def __init__(self, text: str, status: int = 422):
        self.text, self.status = text, status


@app.exception_handler(Refused)
async def refused(_: Request, e: Refused):
    return JSONResponse({"error": e.text}, e.status)


@app.middleware("http")
async def no_copies(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api") else "no-cache"
    return response


async def _parse(request: Request, model):
    size, parts = 0, []
    async for part in request.stream():
        size += len(part)
        if size > MAX_BODY:
            raise Refused("These files are larger than 8 MB together. Take one panel or one topic at a time.", 413)
        parts.append(part)
    try:
        return model.model_validate_json(b"".join(parts) or b"{}")
    except ValidationError as e:
        first = e.errors()[0]
        where = ".".join(str(p) for p in first["loc"]) or "request"
        if first["type"] == "string_too_long":
            raise Refused(f"The {where} is too long: at most {first['ctx']['max_length']:,} characters") from None
        raise Refused(f"{where}: {first['msg']}") from None


@lru_cache(maxsize=6)
def _sample(codebook: str):
    book = coder.parse_codebook(codebook)
    who, survey, turns = sample.study()
    ticks = [{**s, "marks": [m for m in s["ticked"].split("; ") if m]} for s in survey]
    study = intake.assemble(who, ticks, turns)
    return study, book, intake.code(study, book)


_sample_lock = threading.Lock()


def _load(ask: Ask):
    text = ask.codebook if ask.codebook is not None else sample.CODEBOOK
    try:
        if ask.files:
            book = coder.parse_codebook(text)
            study, base = intake.from_files(ask.files.respondents, ask.files.survey, ask.files.turns, book), None
        else:
            with _sample_lock:
                study, book, base = _sample(text)
    except (coder.CodebookError, intake.DataError) as e:
        raise Refused(str(e)) from None
    if ask.topic and ask.topic not in study.topics:
        raise Refused(f"There is no topic {ask.topic!r} in these data")
    changes = [intake.Change(c.interview, c.reason, c.action, c.turn) for c in ask.changes]
    coded = intake.code(study, book, changes, base) if changes or base is None else base
    return study, book, coded


async def _run(request: Request, model, work):
    size = request.headers.get("content-length", "")
    large = not size.isdigit() or int(size) > LARGE_BODY
    async with _large if large else nullcontext():
        try:
            async with asyncio.timeout(UPLOAD_SECONDS):
                ask = await _parse(request, model)
        except TimeoutError:
            raise Refused("The upload took too long. Try again on a faster connection.", 408) from None
        return await run_in_threadpool(work, ask)


def _ledger(ask: Ask):
    study, book, coded = _load(ask)
    out = ledger.build(intake.rows(study, coded, book), book, ledger.Settings(ask.floor, ask.correct, ask.topic))
    return out | {"topics": study.topics, "columns": list(study.columns), "left_out": study.left_out,
                  "codebook": ask.codebook if ask.codebook is not None else sample.CODEBOOK}


@app.post("/api/ledger")
async def get_ledger(request: Request):
    return await _run(request, Ask, _ledger)


def _groups(ask: GroupAsk):
    study, book, coded = _load(ask)
    if ask.column not in study.columns:
        raise Refused(f"There is no group column {ask.column!r} in these data")
    rows = [r for r in intake.rows(study, coded, book) if not ask.topic or r.topic == ask.topic]
    return ledger.for_whom(rows, book, ask.column)


@app.post("/api/for-whom")
async def for_whom(request: Request):
    return await _run(request, GroupAsk, _groups)


def _bin(i: intake.Interview, found: dict[str, coder.Found], reason: str) -> str:
    f = found.get(reason)
    if f is None:
        return ""
    if reason in i.ticked:
        return "ticked"
    if f.origin == "prompted":
        return "prompted"
    return "counted" if i.person["order"] == ledger.FIRST else "after_survey"


def _evidence(ask: EvidenceAsk):
    study, book, coded = _load(ask)
    labels = {r.id: r.label for r in book}
    if ask.reason not in labels:
        raise Refused(f"There is no reason {ask.reason!r} in the codebook")
    pool = [i for i in study.interviews if not ask.topic or i.topic == ask.topic]
    if ask.bin == "unread":
        hits = [i for i in pool if coder.unread(i.turns, coded[i.key])]
    else:
        hits = [i for i in pool if _bin(i, coded[i.key], ask.reason) == ask.bin]
    if not hits:
        return {"total": 0, "index": 0, "interview": None}
    index = min(ask.index, len(hits) - 1)
    i = hits[index]
    found, patterns = coded[i.key], coder.compile_book(book)
    unread = {n for n, _ in coder.unread(i.turns, found)}
    turns = [{"turn": n, "speaker": s, "text": t, "unread": n in unread,
              "found": [{"reason": r, "label": labels[r], "origin": f.origin, "named_at": f.named_at, "quote": f.quote}
                        for r, f in found.items() if f.turn == n],
              "names": [labels[r] for r, p in patterns.items() if s == coder.INTERVIEWER and p.search(coder.norm(t))]}
             for n, s, t in i.turns]
    return {"total": len(hits), "index": index, "interview": {
        "key": i.key, "respondent": i.person["respondent"], "panel": i.person["panel"], "order": i.person["order"],
        "weight": i.person["weight"], "topic": i.topic, "position": i.position,
        "groups": {c: i.person[c] for c in study.columns},
        "ticked": [labels[r.id] for r in book if r.id in i.ticked], "ticked_ids": sorted(i.ticked),
        "not_asked": [r.id for r in book if not r.asked], "turns": turns}}


@app.post("/api/evidence")
async def evidence(request: Request):
    return await _run(request, EvidenceAsk, _evidence)


def _reading(ask: ReadingAsk):
    study, book, _ = _load(ask)
    i = next((x for x in study.interviews if x.key == ask.interview), None)
    if i is None:
        raise Refused("This interview is not in the data")
    return i.turns, book


@app.post("/api/second-reading")
async def second_reading(request: Request):
    turns, book = await _run(request, ReadingAsk, _reading)
    out = await run_in_threadpool(reader.second_reading, turns, book)
    labels = {r.id: r.label for r in book}
    for item in out["found"] + out["refused"]:
        item["label"] = labels.get(item["reason"], item["reason"])
    return out


def _coded(ask: Ask):
    study, book, coded = _load(ask)
    out = []
    for r in intake.rows(study, coded, book):
        if ask.topic and r.topic != ask.topic:
            continue
        line = {"respondent": r.person, "panel": r.panel, "order": r.order, "weight": r.weight, "topic": r.topic,
                "follow_ups": r.follow_ups, "words": r.words} | {f"group_{c}": v for c, v in r.groups.items()}
        for x in book:
            line[f"said_{x.id}"] = r.origin.get(x.id, "")
            line[f"ticked_{x.id}"] = int(x.id in r.ticked) if x.asked else ""
        out.append(line)
    return out


@app.post("/api/coded")
async def coded_interviews(request: Request):
    return await _run(request, Ask, _coded)


@app.get("/api/example")
def example():
    """The first 60 people of the invented study, in the form a reader's own files need."""
    who, survey, turns = sample.study()
    keep = {r["respondent"] for r in who[:60]}
    return {"respondents": who[:60], "survey": [s for s in survey if s["respondent"] in keep],
            "turns": [t for t in turns if t["respondent"] in keep], "codebook": sample.CODEBOOK}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.exception_handler(404)
async def not_found(request: Request, _):
    if request.url.path.startswith("/api"):
        return JSONResponse({"error": "There is nothing at this address"}, 404)
    return FileResponse(STATIC / "404.html", 404)
