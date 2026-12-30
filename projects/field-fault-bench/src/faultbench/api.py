from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine

app = FastAPI(title="Field fault bench", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "web" / "index.html"


class Action(BaseModel):
    type: str = Field(max_length=12)
    id: str | None = Field(default=None, max_length=12)
    load: bool = False


class Session(BaseModel):
    case: str = Field(max_length=12)
    actions: list[Action] = Field(default_factory=list, max_length=60)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/start")
def start():
    return {"cases": engine.CASES, "points": engine.POINTS, "commands": engine.COMMANDS, "repairs": {k: v[0] for k, v in engine.REPAIRS.items()}}


@app.post("/api/replay")
def replay(session: Session):
    try:
        return engine.replay(session.case, [a.model_dump() for a in session.actions])
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
