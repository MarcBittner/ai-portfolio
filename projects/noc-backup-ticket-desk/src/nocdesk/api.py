from collections import OrderedDict
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import desk

app = FastAPI(title="NOC backup ticket desk")
INDEX = Path(__file__).parent / "static" / "index.html"
SESSIONS: OrderedDict[str, dict] = OrderedDict()
MAX_SESSIONS = 500


class Action(BaseModel):
    action: str
    note: str = Field("", max_length=600)
    next_step: str = Field("", max_length=300)
    checks: list[int] | None = Field(None, max_length=10)


def session(request: Request, response: Response) -> dict:
    sid = request.cookies.get("sid", "")
    if sid not in SESSIONS:
        sid = uuid4().hex
        SESSIONS[sid] = desk.new_state()
        response.set_cookie("sid", sid, httponly=True, samesite="lax")
        while len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    return SESSIONS[sid]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/api/board")
def board(request: Request, response: Response):
    return desk.board(session(request, response))


@app.post("/api/tickets/{job_id}")
def act(job_id: str, body: Action, request: Request, response: Response):
    state = session(request, response)
    try:
        return desk.act(state, job_id, body.action, body.note, body.next_step, body.checks)
    except KeyError:
        raise HTTPException(404, "No such ticket") from None
    except desk.Refused as e:
        raise HTTPException(409, str(e)) from None


@app.get("/api/handover", response_class=PlainTextResponse)
def handover(request: Request, response: Response):
    return desk.handover(session(request, response))


@app.post("/api/reset")
def reset(request: Request, response: Response):
    state = session(request, response)
    state.clear()
    state.update(desk.new_state())
    return desk.board(state)
