import os
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .ai import reply
from .desk import Desk, Refused
from .diagnose import diagnose

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
app = FastAPI(title="Endpoint agent case desk")
lock = threading.Lock()
desk = Desk()


class Escalation(BaseModel):
    to: Literal["senior", "development"]


class Resolution(BaseModel):
    result: str = Field(max_length=600)


class Log(BaseModel):
    log: str = Field(min_length=1, max_length=20000)


def call(fn):
    with lock:
        try:
            return fn(desk)
        except KeyError:
            raise HTTPException(404, "No such case") from None
        except Refused as e:
            raise HTTPException(409, str(e)) from None


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/queue")
def queue():
    return call(lambda d: d.queue())


@app.get("/api/cases/{cid}")
def view(cid: str):
    return call(lambda d: d.view(cid))


@app.post("/api/cases/{cid}/diagnose")
def run(cid: str):
    return call(lambda d: d.run_diagnosis(cid))


@app.post("/api/cases/{cid}/escalate")
def escalate(cid: str, body: Escalation):
    return call(lambda d: d.escalate(cid, body.to))


@app.post("/api/cases/{cid}/resolve")
def resolve(cid: str, body: Resolution):
    return call(lambda d: d.resolve(cid, body.result))


@app.post("/api/cases/{cid}/article")
def article(cid: str):
    return call(lambda d: d.article(cid))


@app.post("/api/cases/{cid}/reply")
def draft(cid: str, request: Request):
    c = call(lambda d: d.view(cid))
    if not c["diagnosis"]:
        raise HTTPException(409, "Run the diagnosis first. The reply is written from its findings.")
    # outside the lock: the model call can take seconds
    return reply(c, request.client.host if request.client else "")


@app.post("/api/diagnose")
def paste(body: Log):
    return diagnose(body.log)


@app.post("/api/reset")
def reset():
    global desk
    with lock:
        desk = Desk()
    return {"ok": True}
