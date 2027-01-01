"""The web app. It keeps nothing about a visitor: the one choice lives in the visitor's own browser."""

from __future__ import annotations

from enum import Enum
from importlib.resources import files

from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .desk import Desk
from .method import CHOICES, DEFAULT
from .world import NOW, PREV

HERE = files("shelfdrop")
Normal = Enum("Normal", {k: k for k in CHOICES}, type=str)

CHOSEN = Normal(DEFAULT)

app = FastAPI(title="Empty shelf or weak demand", docs_url=None, redoc_url=None, openapi_url=None)
desk = Desk()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/start")
def start() -> dict:
    return {"choices": CHOICES, "default": DEFAULT, "files": desk.files, "rules": desk.rules,
            "before_from": str(PREV), "after_from": str(NOW)}


@app.get("/api/explain")
def explain(normal: Normal = CHOSEN) -> dict:
    return desk.choices[normal.value]


@app.get("/api/steps.csv")
def steps_csv(normal: Normal = CHOSEN) -> Response:
    return Response(desk.csv(normal.value), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="steps-{normal.value}.csv"'})


@app.get("/")
def page() -> FileResponse:
    return FileResponse(str(HERE.joinpath("static/index.html")))


app.mount("/static", StaticFiles(directory=str(HERE.joinpath("static"))), name="static")
