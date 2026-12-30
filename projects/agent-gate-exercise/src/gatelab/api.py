from pathlib import Path
from typing import Annotated

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, gate

app = FastAPI(title="Agent gate exercise")
PAGE = Path(__file__).parent / "static" / "index.html"
Entry = Annotated[str, Field(min_length=1, max_length=80)]
Entries = Annotated[list[Entry], Field(max_length=12)]


class Rules(BaseModel):
    protected: Entries = []
    banned: Entries = []
    max_lines: int = Field(default=0, ge=0, le=100000)
    need_tests: bool = False
    need_criterion: bool = False
    tests_may_not_shrink: bool = False
    known_packages_only: bool = False
    known_packages: Entries = []


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/exercise")
def exercise():
    return {"changes": data.CHANGES, "model": data.MODEL_RULES}


@app.post("/api/run")
def run(rules: Rules):
    sent = rules.model_dump()
    mine = gate.run(sent)
    return {**mine, "instructions": gate.instructions(sent), "room": gate.room(mine, Rules().model_dump())}
