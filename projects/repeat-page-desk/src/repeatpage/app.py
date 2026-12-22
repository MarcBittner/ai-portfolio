from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import engine
from .data import SETTINGS

app = FastAPI(title="Repeat page desk")


class Replay(BaseModel):
    fixes: list[str] = Field(default_factory=list, max_length=50)


class Plan(BaseModel):
    ids: list[str] = Field(default_factory=list, max_length=50)
    keep_break_glass: bool = False


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/replay")
def replay(body: Replay):
    try:
        return engine.replay(body.fixes)
    except KeyError as e:
        raise HTTPException(404, f"unknown page type: {e.args[0]}") from e


@app.get("/api/pages/{page_id}")
def page(page_id: str):
    if page_id not in engine.BY_ID:
        raise HTTPException(404, "unknown page type")
    return engine.detail(page_id)


@app.get("/api/settings")
def settings():
    return [{k: v for k, v in s.items() if k not in ("change", "locks_out")} for s in SETTINGS]


@app.post("/api/plan")
def plan(body: Plan):
    try:
        return engine.plan(body.ids, body.keep_break_glass)
    except KeyError as e:
        raise HTTPException(404, f"unknown setting: {e.args[0]}") from e


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
