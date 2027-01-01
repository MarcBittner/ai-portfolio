import json
import os
import tempfile
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from . import count, log, reading, workflow
from .report import report

WEB = Path(__file__).with_name("web")
ALLOWED = (1, 3, 8)
state = {}


@asynccontextmanager
async def lifespan(_):
    folder = Path(os.environ.get("DATA_DIR") or Path(tempfile.gettempdir()) / f"stepcheck-{os.getpid()}")
    state["steps"] = log.load(log.build(folder / "log.sqlite"))
    state["reading"] = reading.load(state["steps"])
    checked.cache_clear()
    yield


app = FastAPI(title="Rule or agent: step check", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=WEB), name="static")


@lru_cache(maxsize=16)
def checked(allowed, before):
    return report(state["steps"], allowed, before)


def valid(allowed):
    if allowed not in ALLOWED:
        raise HTTPException(422, "Choose 1, 3 or 8 wrong decisions in 100.")
    return allowed


@app.get("/")
def page():
    return FileResponse(WEB / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/story")
def story():
    return {"text": reading.story(), "reading": state["reading"],
            "items": len({c["case_id"] for s in state["steps"] for c in s.cases})}


@app.get("/api/check")
def check(allowed: int = 3, before: int | None = None):
    if before is not None:
        valid(before)
    return checked(valid(allowed), before)


@app.get("/api/count")
def counted():
    return json.loads(count.FILE.read_text())


@app.get("/api/step/{step_id}/package.zip")
def package(step_id: str, allowed: int = 3):
    step = next((s for s in state["steps"] if s.id == step_id), None)
    if step is None:
        raise HTTPException(404, "No such step.")
    try:
        body = workflow.package(step, valid(allowed))
    except ValueError as refused:
        raise HTTPException(409, str(refused)) from None
    return Response(body, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{step_id}-rule.zip"'})
