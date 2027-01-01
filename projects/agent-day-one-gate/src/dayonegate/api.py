"""HTTP layer. Each visitor gets their own directory, kept in memory and never written to disk."""

import asyncio
import contextlib
import logging
import os
import re
from collections import OrderedDict

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import count, data, gate
from .directory import Directory
from .run import prepare

logging.getLogger("mcp").setLevel(logging.WARNING)
WEB = data.ROOT / "web"
MAX_MESSAGE = 2000
MAX_DIRECTORIES = 300
directories: OrderedDict[tuple, Directory] = OrderedDict()
_count: asyncio.Task | None = None


def counted() -> asyncio.Task:
    global _count
    loop = asyncio.get_running_loop()
    if _count is None or _count.get_loop() is not loop:
        _count = loop.create_task(count.run_all())
    return _count


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    if not os.environ.get("SKIP_STARTUP_COUNT"):
        counted()
    yield


app = FastAPI(title="Day-one gate", lifespan=lifespan)


class Prepare(BaseModel):
    sample: str
    message: str = Field(min_length=1, max_length=MAX_MESSAGE)
    department: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/start")
def start() -> dict:
    return {"samples": data.samples(), "departments": list(data.DEPARTMENTS), "max_message": MAX_MESSAGE,
            "policies": gate.POLICY_TEXT, "agent": data.AGENT}


@app.post("/api/prepare")
async def prepare_day_one(body: Prepare, x_visitor: str | None = Header(default=None)) -> dict:
    sample = next((s for s in data.samples() if s["id"] == body.sample), None)
    if sample is None or body.department not in data.DEPARTMENTS:
        raise HTTPException(422, "Pick one of the six messages and one of the listed departments.")
    hire = {**sample["hire"], "department": body.department}
    directory = None
    if x_visitor and re.fullmatch(r"[a-z0-9-]{8,64}", x_visitor):
        # An edited message or record is a new what-if, so it starts from a clean directory.
        key = (x_visitor, body.sample, body.department, body.message)
        directory = directories.get(key) or Directory(hire)
        directories[key] = directory
        directories.move_to_end(key)
        while len(directories) > MAX_DIRECTORIES:
            directories.popitem(last=False)
    return await prepare(hire, sample["sender"], body.message, directory)


@app.post("/api/reset")
def reset(x_visitor: str | None = Header(default=None)) -> dict:
    for key in [k for k in list(directories) if k[0] == x_visitor]:
        directories.pop(key, None)
    return {"status": "reset"}


@app.get("/api/count")
async def the_count() -> dict:
    return await asyncio.shield(counted())


@app.get("/")
def page() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB, check_dir=False), name="static")
