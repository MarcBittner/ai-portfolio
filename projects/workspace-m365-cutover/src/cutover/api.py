from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .data import BY_ID
from .notice import draft
from .plan import state

app = FastAPI(title="Workspace to Microsoft 365 cutover desk")
INDEX = Path(__file__).parent / "static" / "index.html"


class Choices(BaseModel):
    fixed: set[str] = Field(default_factory=set, max_length=200)
    size: int = Field(default=8, ge=2, le=30)
    night_gb: int = Field(default=600, ge=100, le=3000)
    delta: set[str] = Field(default_factory=set, max_length=60)
    applied: set[str] = Field(default_factory=set, max_length=200)


class NoticeRequest(Choices):
    user: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.post("/api/state")
def get_state(c: Choices):
    return state(c.fixed, c.size, c.night_gb, c.delta, c.applied)


@app.post("/api/notice")
def notice(c: NoticeRequest):
    if c.user not in BY_ID or BY_ID[c.user].status == "left":
        raise HTTPException(404, "No such person in the move")
    return draft(c.user, c.fixed, c.size, c.night_gb)
