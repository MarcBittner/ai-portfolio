"""The web API and the page."""

import atexit
import json
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import record, runner, service, sets

WEB = Path(__file__).with_name("web")
COOKIE = "set"
SETS = sets.Sets()
atexit.register(SETS.close_all)


def _sweeper():
    while True:
        time.sleep(15)
        SETS.sweep()


@asynccontextmanager
async def lifespan(_app):
    threading.Thread(target=_sweeper, daemon=True).start()
    yield
    SETS.close_all()


app = FastAPI(title="Duplicate indexer fix check", lifespan=lifespan, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=WEB), name="static")


class Rule(BaseModel):
    rule: Literal["older", "same-name", "idle-same-network"]


class Others(BaseModel):
    break_off: bool = False


def current(request: Request):
    found = SETS.get(request.cookies.get(COOKIE, ""))
    if found is None:
        raise HTTPException(409, "Your set of servers ended after 10 idle minutes. Reload the page.")
    return found


Mine = Annotated[sets.ServerSet, Depends(current)]


def acted(server_set, action):
    try:
        action()
    except service.Refused as refused:
        raise HTTPException(409, str(refused)) from None
    return service.view(server_set)


def saved():
    return {"mode": "saved", "saved": json.loads(record.TARGET.read_text())}


def give(response, token):
    response.set_cookie(COOKIE, token, max_age=86400, httponly=True, samesite="lax")


def open_state(response):
    opened = SETS.open()
    if opened is None:
        return saved()
    token, server_set = opened
    give(response, token)
    return service.view(server_set)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(WEB / "index.html")


@app.get("/playbook")
def playbook():
    return FileResponse(runner.ANSIBLE / "fix.yml", media_type="text/plain; charset=utf-8")


@app.get("/api/state")
def state(request: Request, response: Response):
    found = SETS.get(request.cookies.get(COOKIE, ""))
    return service.view(found) if found else open_state(response)


@app.post("/api/find")
def find(request: Request, response: Response):
    s = SETS.get(request.cookies.get(COOKIE, ""))
    if s is None:
        opened = SETS.open()
        if opened is None:
            return saved()
        token, s = opened
        give(response, token)
    return acted(s, lambda: service.find(s))


@app.post("/api/tryout")
def tryout(body: Rule, s: Mine):
    return acted(s, lambda: service.try_fix(s, body.rule))


@app.post("/api/fix-first")
def fix_first(s: Mine):
    return acted(s, lambda: service.fix(s, "first"))


@app.post("/api/fix-others")
def fix_others(body: Others, s: Mine):
    return acted(s, lambda: service.fix(s, "others", break_off=body.break_off))


@app.post("/api/again")
def again(s: Mine):
    return acted(s, lambda: service.fix(s, "again"))


@app.post("/api/restart")
def restart(s: Mine):
    return acted(s, lambda: service.start_again(s))


@app.post("/api/reset")
def reset(request: Request, response: Response):
    token = request.cookies.get(COOKIE, "")
    found = SETS.get(token)
    if found and found.job and found.job["running"]:
        raise HTTPException(409, "A run is going. Reset after it has finished.")
    SETS.end(token)
    return open_state(response)
