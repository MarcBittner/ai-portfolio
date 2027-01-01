"""The web side: one page, one desk for each visitor, kept in memory."""

import json
import secrets
import threading
from collections import OrderedDict
from functools import cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from . import count, engine, view
from .data import two_nights, vendor_rename

PAGE = (Path(__file__).parent / "web" / "index.html").read_text()
MAX_VISITORS = 300
COOKIE = "visit"

app = FastAPI(title="Which numbers can we use?")
_desks: OrderedDict[str, engine.Desk] = OrderedDict()
_lock = threading.Lock()


@cache
def _night():
    monday, agreed = two_nights()
    return monday, vendor_rename(agreed)


@cache
def _count():
    return count.run()


def _desk(request: Request, response: Response) -> engine.Desk:
    """Call with the lock held."""
    token = request.cookies.get(COOKIE)
    if token not in _desks:
        token = secrets.token_urlsafe(16)
        _desks[token] = engine.Desk(*_night())
        response.set_cookie(COOKIE, token, httponly=True, samesite="lax")
        while len(_desks) > MAX_VISITORS:
            _desks.popitem(last=False)
    _desks.move_to_end(token)
    return _desks[token]


class Approval(BaseModel):
    reading: Literal["same", "without_fee", "without_interest"]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def page():
    return PAGE


@app.get("/api/state")
def state(request: Request, response: Response):
    with _lock:
        return view.state(_desk(request, response))


@app.post("/api/check")
def check(request: Request, response: Response):
    with _lock:
        desk = _desk(request, response)
        desk.check()
        return view.state(desk)


@app.post("/api/repair")
def repair(approval: Approval, request: Request, response: Response):
    with _lock:
        desk = _desk(request, response)
        result = desk.repair(approval.reading)
        return {**view.state(desk), "result": result}


@app.post("/api/reset")
def reset(request: Request, response: Response):
    with _lock:
        _desks.pop(request.cookies.get(COOKIE), None)
        return view.state(engine.Desk(*_night()))


@app.get("/api/log")
def log(request: Request):
    with _lock:
        desk = _desks.get(request.cookies.get(COOKIE))
        entries = desk.log() if desk else []
    return Response(json.dumps(entries, indent=2), media_type="application/json",
                    headers={"content-disposition": 'attachment; filename="repair-log.json"'})


@app.get("/api/count")
def how_often():
    return _count()
