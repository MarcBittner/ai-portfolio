from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import desk, hl7
from .data import FEEDS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="HL7 cutover parity desk")


class State(BaseModel):
    fixes: list[str] = Field(default=[], max_length=20)
    accepted: dict[str, str] = Field(default={}, max_length=30)
    signed: list[str] = Field(default=[], max_length=10)


class Message(BaseModel):
    feed: str
    message: str = Field(max_length=8000)
    fixes: list[str] = Field(default=[], max_length=20)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/replay")
def replay(state: State):
    return desk.replay(set(state.fixes), {k: v[:300] for k, v in state.accepted.items()}, set(state.signed))


@app.post("/api/transform")
def transform(body: Message):
    feed = next((f for f in FEEDS if f["id"] == body.feed), None)
    if feed is None:
        raise HTTPException(404, "Unknown feed")
    try:
        return {"output": hl7.transform(feed["transform"], body.message.strip(), body.fixes)}
    except hl7.BadMessage as error:
        raise HTTPException(422, str(error)) from error
