"""The web side: one page, one question to ask. A visitor sends a choice from a menu and nothing else."""

import pathlib
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .check import check
from .files import CHANGES, load
from .score import first_run, score

WEB = pathlib.Path(__file__).resolve().parents[2] / "web"
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'self'",
    "Referrer-Policy": "no-referrer",
}
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Ask(BaseModel):
    change: Literal["first-draft", "closed-in-a-hurry", "closed-properly", "live"]


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers.update(HEADERS)
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/changes")
def changes():
    return [{"id": key, "label": label} for key, (label, _) in CHANGES.items()]


@app.post("/api/check")
def run(ask: Ask):
    result = check(load(ask.change))
    hand, helper = score("hand.json"), score("helper20.json")
    result["count"] = {"hand": hand, "helper": helper, "helper_first": first_run("helper20-first-run.json")}
    return result


@app.get("/")
def page():
    return FileResponse(WEB / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(WEB / "app.js", media_type="text/javascript")


@app.get("/style.css")
def style():
    return FileResponse(WEB / "style.css", media_type="text/css")
