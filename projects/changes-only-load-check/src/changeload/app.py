"""The web app. It keeps nothing between requests, so visitors cannot see each other."""

import json
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import data, random_nights, readers, run

_WHAT = {
    "normal": "New and changed orders arrive in the sequence they happened.",
    "late": "A correction arrives first. The older change it replaces arrives later.",
    "deleted": "One order is removed in the order system.",
    "twice": "Some changes are sent a second time.",
}
# One run at a time keeps memory inside a small container.
_one_at_a_time = threading.Lock()

app = FastAPI(title="Changes-only load check", docs_url=None, redoc_url=None, openapi_url=None)


class Ask(BaseModel):
    night: Literal["normal", "late", "deleted", "twice"]
    reader: Literal["firm", "plant", "finance"]


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/start")
def start() -> dict:
    checked = None
    if random_nights.RESULT_FILE.exists():
        checked = json.loads(random_nights.RESULT_FILE.read_text())
    return {
        "nights": [{"key": k, "label": v, "what": _WHAT[k]} for k, v in data.NIGHTS.items()],
        "readers": [
            {"key": k, "label": r["label"], "sees": r["sees"]} for k, r in readers.READERS.items()
        ],
        "random_nights": checked,
    }


@app.post("/api/run")
def run_both(ask: Ask) -> dict:
    with _one_at_a_time:
        return run.run_night(ask.night, ask.reader)


app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True))
