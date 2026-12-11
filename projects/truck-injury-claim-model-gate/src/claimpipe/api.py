from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, mcp
from .extract import read_note
from .notes import NOTES
from .pipeline import Ledger, run
from .releases import RELEASES

app = FastAPI(title="truck-injury-claim-model-gate")
ledger = Ledger()
STATIC = Path(__file__).parent / "static"


class Approval(BaseModel):
    approver: str = Field(max_length=40)


class Note(BaseModel):
    text: str = Field(min_length=10, max_length=600)


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0][:64]


def _known(rid: str) -> str:
    if rid not in RELEASES:
        raise HTTPException(404, "unknown release")
    return rid


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/releases")
def releases():
    return {"releases": [{"id": k, "title": v["title"], "author": v["author"], "diff": v["diff"]} for k, v in RELEASES.items()], "sample_note": NOTES[19]["text"]}


@app.post("/api/releases/{rid}/run")
def run_release(rid: str):
    return run(_known(rid))


@app.post("/api/releases/{rid}/investigate")
def investigate(rid: str, request: Request):
    return agent.investigate(_known(rid), _visitor(request))


@app.post("/api/releases/{rid}/approve")
def approve(rid: str, body: Approval):
    ok, why = ledger.approve(run(_known(rid)), body.approver)
    return {"accepted": ok, "reason": why}


@app.get("/api/ledger")
def get_ledger():
    return {"entries": ledger.entries[-8:]}


@app.post("/api/extract")
def extract_note(body: Note, request: Request):
    return read_note(body.text, _visitor(request))


@app.post("/mcp")
def mcp_endpoint(msg: dict):
    reply = mcp.handle(msg)
    return reply if reply is not None else Response(status_code=202)
