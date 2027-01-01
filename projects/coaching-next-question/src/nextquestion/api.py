import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import engine
from .records import RECORDS
from .talks import TALKS

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="What do you ask next?", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _known(leader: str) -> str:
    if leader not in TALKS:
        raise HTTPException(404, "There is no such leader.")
    return leader


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/api/leaders")
def leaders():
    keys = ("name", "role", "brief", "goal", "opening")
    return [{"id": leader, **{k: t[k] for k in keys}} for leader, t in TALKS.items()]


@app.get("/api/leaders/{leader}/record")
def record(leader: str):
    return {**RECORDS[_known(leader)], "figures": engine.figure_list(leader)}


@app.get("/api/leaders/{leader}/talk")
def talk(leader: str, choices: str = ""):
    # Nothing is stored: the three letters are the whole of a visitor's run.
    if not re.fullmatch(r"[abc]{0,3}", choices):
        raise HTTPException(422, "A choice is one of a, b or c, at most three of them.")
    return engine.talk(_known(leader), tuple(choices))
