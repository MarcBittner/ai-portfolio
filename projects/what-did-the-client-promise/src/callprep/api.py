import logging
import os
from contextlib import asynccontextmanager
from functools import cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from callprep import corpus, db, evalrun, service

STATIC = Path(__file__).parent / "static"
log = logging.getLogger("callprep")
Answer = Literal["heard", "ad", "partner"]


class Press(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: Answer = "heard"
    next_batch: bool = False


@asynccontextmanager
async def lifespan(_app):
    db.reset()
    yield
    db.close()


app = FastAPI(title="What did the client promise", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(Exception)
async def unexpected(_request, error):
    log.error("request failed", exc_info=error)
    return JSONResponse({"detail": "Could not work it out. Press the button again."}, status_code=500)


@app.get("/health")
def health():
    with db.for_client("none") as cur:
        cur.execute("SELECT 1")
    return {"status": "ok"}


@cache
def kept_aside_count():
    return evalrun.run("aside")


@app.get("/api/state")
def state():
    client = corpus.CLIENTS[service.CLIENT]
    try:
        counts = kept_aside_count()
    except Exception:  # the count is an extra line: the page works without it
        log.exception("count failed")
        counts = None
    return {
        "client": client["name"],
        "coach": corpus.CLIENTS["coaches"][0],
        "question": client["choice"]["question"],
        "answers": client["choice"]["answers"],
        "counts": counts,
    }


@app.post("/api/prepare")
def prepare(press: Press):
    return service.prepare(press.answer, press.next_batch)


@app.get("/api/transcript/{call_id}")
def transcript(call_id: str, turn: int, answer: Answer = "heard"):
    found = service.transcript(call_id[:40], turn, answer)
    if not found:
        raise HTTPException(404, "No such place in this client's calls.")
    return found


if STATIC.is_dir():
    app.mount("/", StaticFiles(directory=STATIC, html=True), name="page")


def main():
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
