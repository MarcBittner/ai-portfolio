import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field, StrictBool, StrictInt, StrictStr

from .desk import Desk, Refused

app = FastAPI(title="Outbound agent ops desk")
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()
lock = threading.Lock()
desk = Desk()


class Approval(BaseModel):
    ids: list[str] | None = None


class Change(BaseModel):
    setting: str = Field(max_length=60)
    value: StrictBool | StrictInt | StrictStr
    approved_by: str = Field(default="", max_length=60)


class Call(BaseModel):
    account_id: str
    budget: str = Field(default="", max_length=300)
    authority: str = Field(default="", max_length=300)
    need: str = Field(default="", max_length=300)
    timing: str = Field(default="", max_length=300)


def guarded(fn):
    with lock:
        try:
            return fn()
        except Refused as ex:
            raise HTTPException(422, str(ex)) from ex


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state():
    return guarded(desk.state)


@app.post("/api/approve")
def approve(body: Approval):
    return guarded(lambda: {"sent": desk.approve(body.ids)})


@app.post("/api/change")
def change(body: Change):
    return guarded(lambda: desk.change(body.setting, body.value, body.approved_by))


@app.post("/api/qualify")
def qualify(body: Call):
    return guarded(lambda: desk.qualify(body.account_id, body.budget, body.authority, body.need, body.timing))


@app.get("/api/weekly", response_class=PlainTextResponse)
def weekly():
    return guarded(desk.weekly)


@app.post("/api/reset")
def reset():
    global desk
    with lock:
        desk = Desk()
    return {"ok": True}
