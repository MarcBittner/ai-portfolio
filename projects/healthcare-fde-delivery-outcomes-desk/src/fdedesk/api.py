from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import domain
from .data import TEAMS

app = FastAPI(title="Healthcare FDE delivery and outcomes desk")
STATIC = Path(__file__).parent / "static"


class Move(BaseModel):
    frm: str
    to: str
    n: int = 1


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/portfolio")
def portfolio():
    return domain.portfolio()


@app.get("/api/team/{team}")
def team(team: str):
    if team not in TEAMS:
        raise HTTPException(404, "unknown team")
    v = domain.team_view(team)
    return {**v, "signoff": domain.signoff(team, v), "outcome": domain.outcome_view(team)}


@app.get("/api/outcomes")
def outcomes():
    return [domain.outcome_view(t) for t in TEAMS]


@app.post("/api/move")
def move(m: Move):
    try:
        return domain.move(m.frm, m.to, m.n)
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=422)


@app.get("/api/suggest")
def suggest():
    return domain.best_move() or {"gain": 0, "reason": "no single move helps without breaking another team"}
