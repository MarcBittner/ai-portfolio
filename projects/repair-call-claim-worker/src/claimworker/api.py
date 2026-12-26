import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import admin, replay, store

app = FastAPI(title="Repair call claim worker")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


class Finish(BaseModel):
    fault: Literal["none", "lost_reply", "not_saved"] = "none"


@app.exception_handler(store.Refused)
def refused(_, e: store.Refused) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, 409)


@app.exception_handler(admin.NoReply)
def no_reply(_, __) -> JSONResponse:
    return JSONResponse({"detail": "No reply from the administrator's system. The authorization may or may not be "
                                   "saved, so the shop gets no number yet."}, 424)


@app.middleware("http")
async def keep_private(request: Request, call_next):
    r = await call_next(request)
    if request.url.path.startswith("/api/"):
        r.headers["cache-control"] = "private, no-store"
    return r


def known(call_id: str) -> str:
    if call_id not in store.CALLS:
        raise HTTPException(404, "No such call")
    return call_id


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "calls": len(store.state()["calls"])}


@app.get("/api/state")
def state() -> dict:
    store.reset_if_idle()
    return store.state()


@app.post("/api/calls/{call_id}/read")
def read(call_id: str) -> dict:
    store.read(known(call_id))
    return store.state()


@app.post("/api/calls/{call_id}/ask")
def ask(call_id: str) -> dict:
    store.ask(known(call_id))
    return store.state()


@app.post("/api/calls/{call_id}/finish")
def finish(call_id: str, body: Finish) -> dict:
    store.finish(known(call_id), body.fault)
    return store.state()


@app.post("/api/calls/{call_id}/recover")
def recover(call_id: str) -> dict:
    store.recover(known(call_id))
    return store.state()


@app.post("/api/replay")
def run_replay() -> dict:
    return replay.run()


@app.post("/api/reset")
def reset() -> dict:
    store.reset()
    return store.state()


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
