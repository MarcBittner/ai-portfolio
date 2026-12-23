from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .service import Conflict, Desk

STATIC = Path(__file__).with_name("static")
app = FastAPI(title="Home energy cancellation desk")
desk = Desk()


def _do(action):
    with desk.lock:
        try:
            return action()
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(404, "No such open project.") from exc


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/numbers")
def numbers() -> dict:
    return _do(desk.numbers)


@app.get("/api/calls")
def calls(capacity: int = Query(15, ge=1, le=60), save_rate: float = Query(0.25, ge=0, le=1)) -> dict:
    return _do(lambda: desk.calls(capacity, save_rate))


@app.post("/api/calls/{project_id}")
def called(project_id: str) -> dict:
    _do(lambda: desk.mark_called(project_id))
    return {"ok": True}


@app.get("/api/model")
def model_health() -> dict:
    return _do(desk.health)


@app.post("/api/model/{action}")
def model_action(action: str) -> dict:
    actions = {"load": desk.load_recent, "retrain": desk.retrain, "promote": desk.promote}
    if action not in actions:
        raise HTTPException(404, "No such action.")

    def run() -> dict:
        actions[action]()
        return desk.health()

    return _do(run)


@app.get("/api/data")
def data_checks() -> dict:
    return _do(desk.data_checks)


@app.post("/api/data/load")
def load_feed() -> dict:
    def run() -> dict:
        desk.load_feed()
        return desk.data_checks()

    return _do(run)


@app.post("/api/reset")
def reset() -> dict:
    _do(desk.reset)
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
