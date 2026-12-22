from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import narrate, rules
from .data import RELEASES

app = FastAPI(title="Design control review desk")
STATIC = Path(__file__).parent / "static"


class Review(BaseModel):
    release: str
    fixed: list[str] = Field(default_factory=list, max_length=60)


def _run(body: Review) -> dict:
    if body.release not in RELEASES:
        raise HTTPException(404, "unknown release")
    return rules.evaluate(body.release, body.fixed)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/releases")
def releases() -> list[dict]:
    return [{"id": i, "title": r["title"], "team": r["team"]} for i, r in RELEASES.items()]


@app.post("/api/review")
def review(body: Review) -> dict:
    return _run(body)


@app.post("/api/note")
def note(body: Review) -> dict:
    return narrate.note(_run(body))


@app.post("/api/packet", response_class=PlainTextResponse)
def packet(body: Review) -> str:
    return rules.packet(_run(body))
