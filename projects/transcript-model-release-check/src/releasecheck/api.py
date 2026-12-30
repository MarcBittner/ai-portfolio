from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import content, dataprep
from .scoring import release_check, words

app = FastAPI(title="Transcript model release check", docs_url=None, redoc_url=None)
INDEX = Path(__file__).parent / "static" / "index.html"
MAX_LINES, MAX_WORDS = 40, 80


class Limits(BaseModel):
    max_wer_rise: float = Field(1.0, ge=0, le=100)
    max_new_meaning: int = Field(0, ge=0, le=1000)


class Check(Limits):
    candidate: str = Field("candidate1", pattern="^candidate[12]$")


class Own(Limits):
    reference: str = Field(max_length=12000)
    current: str = Field(max_length=12000)
    new: str = Field(max_length=12000)


def parse(field: str, block: str) -> list[dict]:
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    if not 1 <= len(lines) <= MAX_LINES:
        raise HTTPException(422, f"{field}: give 1 to {MAX_LINES} lines.")
    out = []
    for n, line in enumerate(lines, 1):
        speaker, colon, text = line.partition(":")
        if not colon or not speaker.strip():
            raise HTTPException(422, f"{field}: line {n} needs the form 'Speaker: words'.")
        if len(words(text)) > MAX_WORDS:
            raise HTTPException(422, f"{field}: line {n} has more than {MAX_WORDS} words.")
        out.append({"speaker": speaker.strip(), "text": text.strip()})
    return out


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/check")
def check(body: Check):
    return release_check(
        content.segments(), content.outputs("current"), content.outputs(body.candidate), body.model_dump()
    )


@app.post("/api/own")
def own(body: Own):
    said, current, new = (parse(f, getattr(body, f)) for f in ("reference", "current", "new"))
    for field, rows in (("current", current), ("new", new)):
        if len(rows) != len(said):
            raise HTTPException(422, f"{field}: has {len(rows)} lines, the reference has {len(said)}.")
    if any(not words(s["text"]) for s in said):
        raise HTTPException(422, "reference: every line needs at least one word.")
    segments = [{**s, "condition": "Your lines"} for s in said]
    return release_check(segments, current, new, body.model_dump())


@app.get("/api/training")
def training():
    return dataprep.screen(content.TRAINING_ROWS, [s["text"] for s in content.segments()])
