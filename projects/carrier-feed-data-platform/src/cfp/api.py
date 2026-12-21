"""FastAPI service and one-page UI. State is in memory; /api/reset restores the starting warehouse."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from cfp import __version__, data, iac
from cfp.llm import Assistant
from cfp.observe import RULES
from cfp.pipeline import Warehouse, load_models, order, tests

STATIC = Path(__file__).parent / "static"
FILES = data.files()
app = FastAPI(title="carrier-feed-data-platform", version=__version__)
state: dict = {}
assistant = Assistant()


def reset() -> None:
    state["wh"] = Warehouse()


reset()


class FileIn(BaseModel):
    file: str


def _file(name: str) -> dict:
    if name not in FILES:
        raise HTTPException(404, f"unknown file {name!r}")
    return FILES[name]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "feeds": len(data.FEEDS), "files": len(FILES)}


@app.get("/api/feeds")
def feeds() -> dict:
    return data.FEEDS


@app.get("/api/files")
def files() -> list[dict]:
    ran = {r["file"]: r["status"] for r in state["wh"].runs}
    return [{"name": n, "feed": f["feed"], "note": f["note"], "lines": f["content"].count("\n"), "head": f["content"].splitlines()[0], "last_status": ran.get(n)} for n, f in FILES.items()]


@app.post("/api/classify")
def classify(body: FileIn) -> dict:
    f = _file(body.file)
    return {"file": body.file, **assistant.classify(body.file, f["content"])}


@app.post("/api/run")
def run(body: FileIn) -> dict:
    f = _file(body.file)
    if f["feed"] is None:
        raise HTTPException(409, "no feed configuration for this file: classify it and add a feed first")
    result = state["wh"].ingest(body.file, f["feed"], f["content"])
    if result["failure"]:
        result["summary"] = assistant.summarize_failure(f["feed"], result)
    return result


@app.get("/api/models")
def models() -> dict:
    m = load_models()
    return {"order": order(m), "models": m, "tests": tests()}


@app.get("/api/mart")
def mart() -> list[dict]:
    try:
        return state["wh"].mart()
    except Exception:
        return []


@app.get("/api/iac/{feed}")
def infra(feed: str) -> dict:
    if feed not in data.FEEDS:
        raise HTTPException(404, f"unknown feed {feed!r}")
    return iac.render(feed)


@app.get("/api/observability")
def observability() -> dict:
    wh: Warehouse = state["wh"]
    return {"rules": RULES, "history": wh.history, "runs": wh.runs}


@app.post("/api/reset")
def do_reset() -> dict:
    reset()
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
