import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from checkcall import agent, db, samples

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
LOCK = threading.Lock()


@asynccontextmanager
async def lifespan(_: FastAPI):
    agent.setup()
    yield


app = FastAPI(title="Carrier check call agent", lifespan=lifespan)


class Start(BaseModel):
    shipper_down: bool = False


class Reply(BaseModel):
    text: str = Field(min_length=1, max_length=400)


class Decision(BaseModel):
    approve: bool


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/loads")
def loads() -> dict:
    with db.connect() as c:
        rows = c.execute("SELECT l.*, (SELECT max(id) FROM calls WHERE load_id = l.id) AS call_id "
                         "FROM loads l ORDER BY l.id").fetchall()
    return {"now": db.NOW, "loads": [{**r, "replies": samples.replies(r)} for r in rows]}


def found(call_id: int) -> dict:
    view = agent.view(call_id)
    if not view:
        raise HTTPException(404, "No such call. The sample data may have been reset.")
    return view


def expect(call_id: int, phase: str) -> dict:
    view = found(call_id)
    if view["phase"] != phase:
        raise HTTPException(409, "The call has already moved on.")
    return view


@app.get("/api/calls/{call_id}")
def call(call_id: int) -> dict:
    return found(call_id)


@app.post("/api/loads/{load_id}/call")
def start(load_id: str, body: Start) -> dict:
    with LOCK:
        if not agent.get_load(load_id):
            raise HTTPException(404, "No such load.")
        return found(agent.start(load_id, body.shipper_down))


@app.post("/api/calls/{call_id}/reply")
def reply(call_id: int, body: Reply) -> dict:
    with LOCK:
        expect(call_id, "reply")
        agent.reply(call_id, body.text)
        return found(call_id)


@app.post("/api/calls/{call_id}/review")
def review(call_id: int, body: Decision) -> dict:
    with LOCK:
        if body.approve and not expect(call_id, "review")["waiting"]["can_approve"]:
            raise HTTPException(409, "There is no location and ETA to approve.")
        expect(call_id, "review")
        agent.decide(call_id, body.approve)
        return found(call_id)


@app.post("/api/calls/{call_id}/retry")
def retry(call_id: int) -> dict:
    with LOCK:
        expect(call_id, "failed")
        agent.retry(call_id)
        return found(call_id)


@app.post("/api/reset")
def reset() -> dict:
    with LOCK:
        agent.setup()
    return {"status": "ok"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
