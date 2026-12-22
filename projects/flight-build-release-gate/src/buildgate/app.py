import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .core import Board, Refused

STATIC = Path(__file__).parent / "static"
board = Board()
lock = threading.Lock()
app = FastAPI(title="Flight build release gate")


class Action(BaseModel):
    approver: str = Field("", max_length=60)
    reason: str = Field("", max_length=200)


def act(pid: str, fn, *args) -> dict:
    with lock:
        if pid not in board.programs:
            raise HTTPException(404, "Unknown program")
        try:
            fn(pid, *args)
        except Refused as e:
            raise HTTPException(409, str(e)) from e
        return board.view(pid)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/programs")
def programs():
    with lock:
        return [board.view(pid) for pid in board.programs]


@app.get("/api/programs/{pid}/record", response_class=PlainTextResponse)
def record(pid: str):
    with lock:
        if pid not in board.programs:
            raise HTTPException(404, "Unknown program")
        return board.release_record(pid)


@app.post("/api/programs/{pid}/reapply-config")
def reapply(pid: str):
    return act(pid, board.reapply_config)


@app.post("/api/programs/{pid}/run-bench")
def run_bench(pid: str):
    return act(pid, board.run_bench)


@app.post("/api/programs/{pid}/promote")
def promote(pid: str, body: Action):
    return act(pid, board.promote, body.approver)


@app.post("/api/programs/{pid}/rollback")
def rollback(pid: str, body: Action):
    return act(pid, board.rollback, body.approver, body.reason)


@app.post("/api/reset")
def reset():
    with lock:
        board.reset()
    return {"status": "reset"}
