"""The one page and its two calls. No sign-in: a press works on its own copy and keeps nothing."""

from __future__ import annotations

import json
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import data
from .check import CHOICES, Busy, Env, day
from .count import RECORDED

WEB = Path(__file__).resolve().parent / "web"


@asynccontextmanager
async def lifespan(app: FastAPI):
    folder = os.environ.get("DATA_DIR") or Path(tempfile.gettempdir()) / f"paymove-{os.getpid()}"
    app.state.env = Env(folder)
    yield
    app.state.env.close()


app = FastAPI(title="Payroll server move check", lifespan=lifespan)


class Press(BaseModel):
    choice: Literal["A", "B", "C"]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(WEB / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(WEB / "app.js", media_type="text/javascript")


@app.get("/style.css")
def style():
    return FileResponse(WEB / "style.css", media_type="text/css")


@app.get("/api/start")
def start():
    return {
        "choices": [{"value": k, "label": label, "address": data.gateway_url(host)} for k, (host, label) in CHOICES.items()],
        "switch_off": day(data.SWITCH_OFF_DAY),
        "count": json.loads(RECORDED.read_text()),
    }


@app.post("/api/check")
def check(press: Press):
    try:
        return app.state.env.run(press.choice)
    except Busy:
        raise HTTPException(409, "Other checks are running. Press the button again in a moment.") from None
