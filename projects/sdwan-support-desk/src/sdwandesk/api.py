from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import notes, tickets, turnup

app = FastAPI(title="SD-WAN support desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Choice(BaseModel):
    fix: str


class DraftIn(Choice):
    use_model: bool = False


def _known(tid: str, fid: str | None = None) -> None:
    t = tickets.BY_ID.get(tid)
    if t is None or (fid is not None and fid not in {f["id"] for f in t["fixes"]}):
        raise HTTPException(404, "no such ticket or fix")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/api/tickets")
def queue() -> list[dict]:
    keys = ("id", "priority", "customer", "site", "title")
    return sorted(
        ({k: t[k] for k in keys} for t in tickets.TICKETS), key=lambda t: (t["priority"], t["id"])
    )


@app.get("/api/tickets/{tid}")
def ticket(tid: str) -> dict:
    _known(tid)
    return tickets.view(tid)


@app.post("/api/tickets/{tid}/test")
def test(tid: str, body: Choice) -> dict:
    _known(tid, body.fix)
    return tickets.test_fix(tid, body.fix)


@app.post("/api/tickets/{tid}/draft")
def draft(tid: str, body: DraftIn, request: Request) -> dict:
    _known(tid, body.fix)
    visitor = request.headers.get("cf-connecting-ip") or (
        request.client.host if request.client else ""
    )
    try:
        return notes.draft(tid, body.fix, body.use_model, visitor)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/turnup/sample")
def sample() -> turnup.Order:
    return turnup.SAMPLE


@app.post("/api/turnup")
def turn_up(order: turnup.Order) -> dict:
    return turnup.plan(order)
