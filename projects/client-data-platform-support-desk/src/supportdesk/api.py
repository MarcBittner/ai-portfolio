from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from .desk import Desk, Refused

app = FastAPI(title="Client data platform support desk")
desk = Desk()
lock = threading.Lock()


def _call(fn, *args):
    with lock:
        try:
            return fn(*args)
        except KeyError:
            raise HTTPException(404, "no such ticket") from None
        except Refused as e:
            raise HTTPException(409, str(e)) from None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/tickets")
def tickets():
    return _call(desk.queue)


@app.get("/api/tickets/{tid}")
def ticket(tid: str):
    return _call(desk.view, tid)


@app.post("/api/tickets/{tid}/diagnose")
def diagnose(tid: str):
    return _call(desk.diagnose, tid)


@app.post("/api/tickets/{tid}/test-fix")
def test_fix(tid: str):
    return _call(desk.test_fix, tid)


@app.post("/api/tickets/{tid}/apply")
def apply(tid: str):
    return _call(desk.apply, tid)


@app.post("/api/tickets/{tid}/update")
def update(tid: str):
    return _call(desk.draft_update, tid)


@app.post("/api/tickets/{tid}/close")
def close(tid: str):
    return _call(desk.close, tid)


@app.post("/api/reset")
def reset():
    _call(desk.reset)
    return {"status": "reset"}
