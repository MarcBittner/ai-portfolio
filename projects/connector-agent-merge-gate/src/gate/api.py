from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from . import engine
from .data import BY_ID

app = FastAPI(title="Connector agent merge gate")


def _gates(gates: str | None):
    if gates is None:
        return tuple(engine.GATES)
    return tuple(g for g in gates.split(",") if g in engine.GATES)


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/board")
def board(gates: str | None = None, fixed: str = Query("")):
    return engine.board(_gates(gates), tuple(fixed.split(",")))


@app.get("/api/changes/{change_id}")
def change(change_id: str, rev: int = 1, gates: str | None = None):
    if change_id not in BY_ID or rev not in (1, 2) or (rev == 2 and not engine.has_fix(change_id)):
        raise HTTPException(404, "No such change or revision")
    return engine.detail(change_id, rev, _gates(gates))
