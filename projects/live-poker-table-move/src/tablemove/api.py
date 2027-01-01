import threading
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi import Path as InPath
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import evening, report, servers, trials
from .plan import NoRoom

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Live poker table move", docs_url=None, redoc_url=None, openapi_url=None)
# One evening at a time: the machine is small. The log of the last run of each choice is kept for
# looking up a table; a run with the same choice always comes out the same, so visitors cannot differ.
_running = threading.Lock()
_logs = {}


class Move(BaseModel):
    choice: evening.Choice


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    saved = trials.saved()
    return {"best": saved["best"], "names": report.NAMES, "comparison": report.comparison(saved), "trials": saved}


@app.post("/api/move")
def move(body: Move):
    with _running:
        try:
            night, result = evening.result(body.choice)
        except NoRoom as error:
            raise HTTPException(409, str(error)) from error
        if old := _logs.pop(body.choice, None):
            old.close()
        _logs[body.choice] = night.log
    return result | {
        "sentence": report.sentence(result),
        "release": report.release_line(),
        "leader": report.leader_lines(result),
        "moved": sorted(night.moved_at),
    }


@app.get("/api/tables/{number}")
def table(number: Annotated[int, InPath(ge=1, le=180)], choice: evening.Choice = "now"):
    with _running:
        log = _logs.get(choice)
        if log is None:
            raise HTTPException(409, "Move the tables first.")
        if log.owner(number) is None:
            raise HTTPException(404, "No such table.")
        return servers.public_view(log, number)


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
