"""FastAPI service and one-page UI. State is in memory."""

from __future__ import annotations

import time
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from tcfuzz import __version__, evaluate, fuzzer, gate, llm, planner
from tcfuzz import target as t

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Telecommand fuzzing gate", version=__version__)
_tickets: list[dict] = []


def _release(r: str) -> str:
    if r not in t.RELEASES:
        raise HTTPException(404, f"unknown release {r!r}")
    return r


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.configured()}


@app.get("/api/releases")
def releases() -> list[dict]:
    return [{"id": k, "note": v["note"]} for k, v in t.RELEASES.items()]


class ReleaseReq(BaseModel):
    release: str


@app.post("/api/gate")
def run_gate(req: ReleaseReq) -> dict:
    return gate.run(_release(req.release))


class ReplayReq(BaseModel):
    release: str
    frames: list[str] = Field(min_length=1, max_length=8)


@app.post("/api/replay")
def replay(req: ReplayReq) -> dict:
    if any(len(f) > 1000 for f in req.frames):
        raise HTTPException(422, "frame too long")
    try:
        frames = [bytes.fromhex(f) for f in req.frames]
    except ValueError as exc:
        raise HTTPException(422, "frames must be hex") from exc
    out = t.replay(_release(req.release), frames)
    return {k: out[k] for k in ("fault", "detail", "frame", "log")}


@lru_cache(maxsize=1)
def _baseline() -> dict:
    return {**fuzzer.random_bytes_campaign("1.0"), "structured_found": len(gate.run("1.0")["findings"]),
            "total": len(t.DEFECTS)}


@app.get("/api/baseline")
def baseline() -> dict:
    return _baseline()


class PlanReq(BaseModel):
    release: str
    use_model: bool = False


@app.post("/api/plan")
def plan(req: PlanReq, request: Request) -> dict:
    return planner.plan(_release(req.release), req.use_model, _visitor(request))


@app.get("/api/bad-plan")
def bad_plan() -> dict:
    try:
        planner.validate(planner.BAD_PROPOSAL)
    except planner.Rejected as exc:
        return {"proposal": planner.BAD_PROPOSAL, "rejected": str(exc)}
    return {"proposal": planner.BAD_PROPOSAL, "rejected": ""}


class TicketReq(BaseModel):
    release: str
    defect: str
    approver: str = Field(min_length=1, max_length=60)


@app.post("/api/tickets")
def file_ticket(req: TicketReq) -> dict:
    result = gate.run(_release(req.release))
    f = next((x for x in result["findings"] if x["defect"] == req.defect), None)
    if not f:
        raise HTTPException(409, "no reproducing crash for that defect on this release")
    existing = next((x for x in _tickets if x["defect"] == req.defect), None)
    if existing:
        return {**existing, "duplicate": True}
    ticket = {"id": f"PSEC-{len(_tickets) + 1}", "release": req.release, "defect": f["defect"], "title": f["title"],
              "severity": f["severity"], "access": f["access"], "fix": f["fix"], "replay": f["replay"],
              "approved_by": req.approver, "at": time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime())}
    _tickets.append(ticket)
    return {**ticket, "duplicate": False}


@app.get("/api/tickets")
def tickets() -> list[dict]:
    return _tickets


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluate.report()


@app.get("/api/eval")
def evaluation() -> dict:
    return _eval()
