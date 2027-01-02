"""The page and its one address: POST /api/forecast with A, B or C."""

import json
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from breadrows import maker, run, score

WEB = Path(__file__).parent / "web"


class Choice(BaseModel):
    way: Literal["A", "B", "C"]


@lru_cache(maxsize=1)
def page():
    return run.Page()


@lru_cache(maxsize=1)
def check():
    """The count on the 30 check shops: the same for every visitor, so worked out once."""
    found = score.count(page().model)
    found["fit"] = json.loads((maker.DATA / "fit.json").read_text())
    return found


@asynccontextmanager
async def lifespan(_app):
    check()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/forecast")
def forecast(choice: Choice):
    return {**page().forecast(choice.way), "check": check()}


def _file(name):
    def serve():
        return FileResponse(WEB / name, headers={"Cache-Control": "no-cache"})

    return serve


app.get("/")(_file("index.html"))
app.get("/app.js")(_file("app.js"))
app.get("/style.css")(_file("style.css"))
