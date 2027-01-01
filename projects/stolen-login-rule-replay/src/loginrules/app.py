from importlib import resources
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from . import evening, judge
from .data import load

app = FastAPI(title="Stolen login rule replay", docs_url=None, redoc_url=None)
PAGE = (resources.files(__package__) / "static" / "index.html")


@app.get("/", response_class=HTMLResponse)
def page():
    return PAGE.read_text(encoding="utf-8")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/replay")
def replay(rule: Literal["none", "key", "risk", "bind", "seal"] = "none"):
    return evening.replay(rule)


@app.get("/api/record")
def record():
    return load("record.json")


@app.get("/api/policies/{rule}.json")
def policy(rule: str):
    if rule not in judge.RULES:
        raise HTTPException(404, "No such rule")
    return judge.policy(rule)
