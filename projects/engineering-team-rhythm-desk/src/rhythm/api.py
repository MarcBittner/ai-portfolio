"""FastAPI service. Sign-offs and held one-on-ones live in memory and reset on restart."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from rhythm import __version__, engine
from rhythm.data import AS_OF, TEAMS

STATIC = Path(__file__).parent / "static"
BY_ID = {t["id"]: t for t in TEAMS}
app = FastAPI(title="Engineering team rhythm desk", version=__version__)
_signed: dict[str, dict[str, list[str]]] = {t["id"]: {} for t in TEAMS}
_held: dict[str, dict[str, str]] = {t["id"]: {} for t in TEAMS}


def _team(tid: str) -> dict:
    if tid not in BY_ID:
        raise HTTPException(404, f"unknown team {tid!r}")
    return BY_ID[tid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "teams": len(TEAMS)}


@app.get("/api/teams")
def teams() -> list[dict]:
    return [{"id": t["id"], "title": t["title"], "blurb": t["blurb"]} for t in TEAMS]


@app.get("/api/teams/{tid}")
def team_report(tid: str) -> dict:
    return engine.report(_team(tid), _signed[tid], _held[tid])


class Sign(BaseModel):
    priority: str
    who: str


@app.post("/api/teams/{tid}/sign")
def sign(tid: str, req: Sign) -> dict:
    team = _team(tid)
    pr = next((p for p in team["priorities"] if p["id"] == req.priority), None)
    if pr is None:
        raise HTTPException(404, f"unknown priority {req.priority!r}")
    allowed = {"CTO", team["leads"][pr["area"]]}
    if req.who not in allowed:
        raise HTTPException(422, f"Only {' or '.join(sorted(allowed))} can sign this change.")
    have = set(_signed[tid].get(pr["id"], pr["signed"]))
    have.add(req.who)
    _signed[tid][pr["id"]] = sorted(have)
    return engine.report(team, _signed[tid], _held[tid])


class Held(BaseModel):
    name: str


@app.post("/api/teams/{tid}/one-on-one")
def held(tid: str, req: Held) -> dict:
    team = _team(tid)
    if req.name not in {m[0] for m in team["members"]}:
        raise HTTPException(404, f"unknown person {req.name!r}")
    _held[tid][req.name] = AS_OF.isoformat()
    return engine.report(team, _signed[tid], _held[tid])


@app.post("/api/teams/{tid}/reset")
def reset(tid: str) -> dict:
    team = _team(tid)
    _signed[tid].clear()
    _held[tid].clear()
    return engine.report(team, _signed[tid], _held[tid])


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
