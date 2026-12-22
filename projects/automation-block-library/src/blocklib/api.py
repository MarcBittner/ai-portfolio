import logging
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, engine

app = FastAPI(title="Automation block library")
library = engine.Library()
log = logging.getLogger("uvicorn.error")

Department = Literal["Sales", "Marketing", "Finance"]
Block = Literal["find_policy", "check_limit", "person_approval", "draft_reply", "notify_team"]


class Flow(BaseModel):
    blocks: list[Block] = Field(max_length=5)


class Ask(BaseModel):
    ask: str = Field(min_length=3, max_length=400)


class Outage(BaseModel):
    down: bool


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/library")
def catalog():
    return {"blocks": engine.BLOCKS, "departments": data.DEPARTMENTS, "examples": data.EXAMPLES,
            "policies": [dict(zip(("id", "department", "title", "text"), p)) for p in data.POLICIES]}


@app.get("/api/state")
def state():
    return library.state()


@app.put("/api/flows/{department}")
def edit(department: Department, flow: Flow):
    if len(set(flow.blocks)) != len(flow.blocks):
        raise HTTPException(422, "Each block can be used once.")
    library.edit(department, flow.blocks)
    return library.state()


@app.post("/api/flows/{department}/test")
def test(department: Department):
    return library.test(department)


@app.post("/api/flows/{department}/publish")
def publish(department: Department):
    refused = library.publish(department)
    if refused:
        raise HTTPException(409, refused)
    return library.state()


@app.post("/api/flows/{department}/run")
def run(department: Department, body: Ask):
    result = library.run(department, body.ask)
    if result is None:
        raise HTTPException(409, f"{department} has no published workflow yet.")
    log.info("run department=%s version=%s outcome=%s ms=%s", department, result["version"], result["outcome"],
             result["ms"])
    return result


@app.put("/api/outage")
def outage(body: Outage):
    library.search_down = body.down
    return library.state()


@app.post("/api/reset")
def reset():
    library.reset()
    return library.state()
