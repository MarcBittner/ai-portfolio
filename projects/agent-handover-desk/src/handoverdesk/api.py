from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine
from .content import CASES, CUSTOMERS, TASKS

app = FastAPI(title="Agent handover desk")
PAGE = Path(__file__).parent / "static" / "index.html"
Key = Field(pattern="^(" + "|".join(TASKS) + ")$")


class State(BaseModel):
    customer: str = Field(pattern="^(" + "|".join(CUSTOMERS) + ")$")
    task: str = Key
    calls: list[bool] = Field(default=[], max_length=8)
    written: dict[str, bool] = Field(default={}, max_length=len(TASKS))


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    cases = {k: {"rule": v["rule"], "drafts": [{"case": c, "draft": d} for c, d, _ in v["drafts"]]}
             for k, v in CASES.items()}
    return {"portfolio": engine.portfolio(), "cases": cases}


@app.post("/api/state")
def state(s: State):
    return {"ranking": engine.rank(s.written), "trial": engine.trial(s.task, s.calls, s.written),
            "note": engine.note(s.customer, s.task, s.calls, s.written)}
