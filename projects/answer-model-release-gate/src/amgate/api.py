import threading
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from amgate import __version__, data, pipeline

STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, pipeline.Session] = OrderedDict()
_lock = threading.Lock()

app = FastAPI(title="answer-model-release-gate", version=__version__)


class ReleaseIn(BaseModel):
    batch: Literal["feedback_week", "message_clicks", "bad_labels", "test_leak", "tiny", "later_wording"]
    compress: bool = False


class WeekIn(BaseModel):
    wording: Literal["usual", "later"]


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=120)


def _session(sid: str) -> pipeline.Session:
    sid = (sid or "anon")[:40]
    with _lock:
        if sid not in SESSIONS:
            SESSIONS[sid] = pipeline.Session()
            while len(SESSIONS) > 30:
                SESSIONS.popitem(last=False)
        SESSIONS.move_to_end(sid)
        return SESSIONS[sid]


# one piece of model work at a time: the host is small
_work = threading.Lock()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "records": len(data.DOCS)}


@app.get("/api/state")
def state(x_session: str = Header(default="")) -> dict:
    s = _session(x_session)
    return s.state() | {"batches": data.BATCHES, "test_questions": len(data.HOLDOUT), "records": len(data.DOCS)}


@app.post("/api/release")
def release(body: ReleaseIn, x_session: str = Header(default="")) -> dict:
    s = _session(x_session)
    with _work:
        return s.release(body.batch, body.compress)


@app.post("/api/week")
def week(body: WeekIn, x_session: str = Header(default="")) -> dict:
    s = _session(x_session)
    with _work:
        return s.week(body.wording)


@app.post("/api/rollback")
def rollback(x_session: str = Header(default="")) -> dict:
    s = _session(x_session)
    with _work:
        return s.rollback()


@app.post("/api/ask")
def ask(body: AskIn, x_session: str = Header(default="")) -> dict:
    s = _session(x_session)
    with _work:
        return s.ask(body.question)


@app.post("/api/reset")
def reset(x_session: str = Header(default="")) -> dict:
    with _lock:
        SESSIONS.pop((x_session or "anon")[:40], None)
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
