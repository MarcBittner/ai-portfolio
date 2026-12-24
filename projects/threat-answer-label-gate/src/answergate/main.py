import json
import os
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, Field

from . import gate, model, sample
from .attack import NOTICE
from .judge import assess
from .sources import Pack, SourceError, build, describe, read_documents

MAX_BODY = 2_500_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
app = FastAPI(title="Threat answer label gate")


def _is_day(v: str) -> str:
    if date.fromisoformat(v).isoformat() != v:
        raise ValueError("write the date as 2026-05-25")
    return v


Answer = Annotated[str, Field(max_length=12_000)]
Day = Annotated[str, Field(max_length=10), AfterValidator(_is_day)]
Score = Annotated[int, Field(ge=1, le=5)]


class ModelClaim(BaseModel):
    answer: Literal["A", "B"]
    quote: str = Field(max_length=2000)
    kind: str = Field(max_length=40)
    value: str = Field("", max_length=40)


class Ruling(BaseModel):
    id: str = Field(max_length=60)
    basis: str = Field(max_length=40)
    ruling: Literal["ok", "critical", "major", "minor"]
    reason: str = Field(max_length=500)


class Pair(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    a: Answer
    b: Answer
    as_of: Day
    rulings: list[Ruling] = Field(default=[], max_length=100)
    model_claims: list[ModelClaim] = Field(default=[], max_length=80)


class Scores(BaseModel):
    accuracy: Score
    usefulness: Score


class Choice(Pair):
    choice: Literal["A", "B", "same", "neither"]
    scores: dict[Literal["A", "B"], Scores] = Field(min_length=2)
    note: str = Field("", max_length=2000)
    pinned: bool = False


class SourceRef(BaseModel):
    id: str = Field(max_length=300)
    ref: str = Field(max_length=300)
    date: str = Field(max_length=10)


class Label(Choice):
    id: str = Field(max_length=60)
    reason: str = Field("", max_length=60_000)
    sources: list[SourceRef] = Field(default=[], max_length=100)


class WithSources(BaseModel):
    sources_text: str | None = Field(None, max_length=2_000_000)

    def pack(self) -> Pack:
        return sample.pack() if self.sources_text is None else build(read_documents(self.sources_text))


class PairIn(WithSources):
    pair: Pair


class ChoiceIn(WithSources):
    label: Choice


class LabelsIn(WithSources):
    labels: list[Label] = Field(max_length=60)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"detail": "Send the size of the request."}, 411)
        if int(length) > MAX_BODY:
            return JSONResponse({"detail": "This is too large. The limit is 2.5 MB."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(p) for p in first["loc"] if p != "body")
    return JSONResponse({"detail": f"{where or 'The request'}: {first['msg']}"}, 422)


@app.exception_handler(SourceError)
async def bad_source(_: Request, e: SourceError):
    return JSONResponse({"detail": str(e)}, 422)


def _overview(pack: Pack) -> dict:
    return {"rows": describe(pack), "days": pack.days[-60:], "newest": pack.newest}


def _saved_earlier() -> dict:
    """A label that was right on the day it was made. The vendor revised the fix afterwards."""
    c = next(c for c in sample.CASES if c["id"] == "gateway-may")
    made = gate.label(
        {
            "question": c["question"],
            "a": c["a"],
            "b": c["b"],
            "as_of": c["asked_on"],
            "choice": "A",
            "pinned": False,
            "scores": {"A": {"accuracy": 5, "usefulness": 4}, "B": {"accuracy": 1, "usefulness": 2}},
            "note": "",
            "rulings": [],
            "model_claims": [],
        },
        sample.pack(),
    )
    return made["label"]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return {
        "cases": sample.CASES,
        "sources": _overview(sample.pack()),
        "labels": [_saved_earlier()],
        "attack_notice": NOTICE,
        "sources_text": "\n\n".join(json.dumps(d, indent=1) for d in sample.DOCS),
    }


@app.post("/api/sources")
def read_sources(body: WithSources) -> dict:
    return _overview(body.pack())


@app.post("/api/check")
def check(body: PairIn) -> dict:
    p, pack = body.pair, body.pack()
    texts = {"A": p.a, "B": p.b}
    found = model.accepted([c.model_dump() for c in p.model_claims], p.question, texts, pack)
    result = assess(p.question, texts, pack, p.as_of, [r.model_dump() for r in p.rulings], found)
    if p.a.strip() and p.b.strip():
        advice = gate.advise(result)
    else:
        advice = {
            "choice": None,
            "headline": "One answer only.",
            "why": "Add a second answer to compare them and save a label.",
        }
    return result | {"advice": advice}


@app.post("/api/model-read")
def model_read(body: PairIn) -> dict:
    return model.read(body.pair.question, {"A": body.pair.a, "B": body.pair.b}, body.pack())


@app.post("/api/label")
def save_label(body: ChoiceIn):
    d = body.label
    if not d.a.strip() or not d.b.strip():
        return JSONResponse({"detail": "A label compares two answers. One of them is empty."}, 422)
    result = gate.label(d.model_dump(), body.pack())
    return result if result["ok"] else JSONResponse(result | {"detail": "The label was refused."}, 409)


@app.post("/api/recheck")
def recheck(body: LabelsIn) -> list[dict]:
    return gate.recheck([x.model_dump() for x in body.labels], body.pack())


@app.post("/api/export")
def export(body: LabelsIn) -> dict:
    return gate.export([x.model_dump() for x in body.labels], body.pack())


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
