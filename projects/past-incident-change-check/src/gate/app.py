import os
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .engine import gate
from .history import History
from .incidents import SUITE

ROOT = Path(__file__).resolve().parents[2]
STATIC = Path(__file__).with_name("static")
# The four changes the page offers, in the order it shows them.
CHANGES = ("no-gaps", "tax-per-line", "own-items", "shipping-back")


def load_changes():
    found = {}
    for key in CHANGES:
        folder = ROOT / "changes" / key
        task = next(line.removeprefix("Task: ") for line in (folder / "prompt.txt").read_text().splitlines()
                    if line.startswith("Task: "))
        found[key] = {"key": key, "task": task, "diff": (folder / "change.diff").read_text()}
    return found


@asynccontextmanager
async def lifespan(app):
    work = Path(os.environ.get("GATE_WORK", "/tmp/gate-work"))
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    app.state.history = History(ROOT / "history" / "shop.bundle", work, {i.tag for i in SUITE})
    app.state.changes = load_changes()
    yield


app = FastAPI(title="Past incident change check", lifespan=lifespan)


class CheckRequest(BaseModel):
    change: str
    lastWeek: bool = False


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/changes")
def changes():
    return list(app.state.changes.values())


@app.post("/api/check")
def check(body: CheckRequest):
    change = app.state.changes.get(body.change)
    if change is None:
        raise HTTPException(422, "Choose one of the four changes on the page.")
    return gate(app.state.history, change["diff"], body.lastWeek)


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
