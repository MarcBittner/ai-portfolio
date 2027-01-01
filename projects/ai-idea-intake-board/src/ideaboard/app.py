from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, create_model

from . import board, reading, rules

WEB = Path(__file__).parent / "web"
DEPARTMENTS = ("Claims", "Pharmacy support", "HR", "Finance", "Care scheduling")
SAMPLE_IDS = {i["id"] for i in board.SAMPLE}

Form = create_model("Form", __config__=ConfigDict(extra="forbid"),
                    **{k: (Literal[tuple(v)], ...) for k, (_, v) in rules.FIELDS.items()})
Change = create_model("Change", __config__=ConfigDict(extra="forbid"),
                      **{k: (Literal[tuple(v)] | None, None) for k, (_, v) in rules.FIELDS.items()})


class Fact(BaseModel):
    fact: str = Field(max_length=40)
    sentence: str = Field(max_length=600)


class Idea(BaseModel):
    id: str = Field(pattern=r"^new-\d{1,3}$")
    name: str = Field(min_length=1, max_length=60)
    department: Literal[DEPARTMENTS]
    text: str = Field("", max_length=600)
    form: Form
    facts: list[Fact] = Field(default_factory=list, max_length=12)
    read_by: str = Field("", max_length=80)


class State(BaseModel):
    changes: dict[str, Change] = Field(default_factory=dict, max_length=40)
    added: list[Idea] = Field(default_factory=list, max_length=20)


class Text(BaseModel):
    text: str = Field(max_length=600)


app = FastAPI(title="AI idea intake board")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/options")
def options():
    return {"fields": [{"key": k, "label": label, "values": values} for k, (label, values) in rules.FIELDS.items()],
            "departments": DEPARTMENTS}


# The visitor's changes live in their browser and come with each request, so visitors share nothing.
@app.post("/api/board")
def get_board(state: State):
    added = [i.model_dump() for i in state.added]
    ids = [i["id"] for i in added]
    if len(set(ids)) != len(ids) or not set(state.changes) <= SAMPLE_IDS | set(ids):
        raise HTTPException(422, "Unknown or repeated idea")
    changes = {k: v.model_dump(exclude_none=True) for k, v in state.changes.items()}
    return board.build(changes, added)


@app.post("/api/read")
def read_text(body: Text):
    return reading.read(body.text)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/", StaticFiles(directory=WEB), name="web")
