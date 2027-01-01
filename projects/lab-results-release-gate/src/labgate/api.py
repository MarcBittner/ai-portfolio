"""No visitor data is kept: every press runs afresh and the answer lives only in the reader's page."""

from __future__ import annotations

from functools import cache
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel

from . import board, count, files, generator, pipeline, rules

app = FastAPI(title="Lab results release gate", docs_url=None, redoc_url=None, openapi_url=None)


@cache
def counted() -> dict:
    return count.load()


class Press(BaseModel):
    delivery: Literal["changed-units", "relabelled", "new-series", "control-doubts", "half-and-weight"]
    policy: Literal["whole", "failed", "warn"]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def page():
    return (files.ROOT / "page.html").read_text(encoding="utf-8")


@app.get("/api/start")
def start():
    return {
        "deliveries": [{"id": k, "name": name} for k, (name, _) in generator.PREPARED.items()],
        "policies": [{"id": k, "name": name} for k, name in pipeline.POLICIES.items()],
    }


@app.post("/api/check")
def check(press: Press):
    return board.check(press.delivery, press.policy, rules.Limits(**counted()["limits"]))


@app.get("/api/count")
def get_count():
    return counted()


@app.get("/api/file/{kind}/{name}", response_class=PlainTextResponse)
def description(kind: str, name: str):
    known = {"product": files.products(), "test": files.contracts()}.get(kind, {})
    if name not in known:
        raise HTTPException(404, "There is no such file.")
    return (files.ROOT / known[name].file).read_text(encoding="utf-8")
