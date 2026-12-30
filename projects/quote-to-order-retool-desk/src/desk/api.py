from __future__ import annotations

import secrets
import time
from collections import OrderedDict, deque
from pathlib import Path
from re import findall

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine, llm

app = FastAPI(title="Workflow retooling desk")
INDEX = Path(__file__).parent / "static" / "index.html"
DESKS: OrderedDict[str, engine.Desk] = OrderedDict()
MAX_DESKS = 500
CALLS: deque[float] = deque()
CALLS_PER_MINUTE = 12


def desk(request: Request, response: Response) -> engine.Desk:
    sid = request.cookies.get("desk", "")
    if sid not in DESKS:
        sid = secrets.token_urlsafe(16)
        DESKS[sid] = engine.Desk()
        while len(DESKS) > MAX_DESKS:
            DESKS.popitem(last=False)
        response.set_cookie("desk", sid, httponly=True, samesite="lax")
    DESKS.move_to_end(sid)
    response.headers["Cache-Control"] = "no-store"
    return DESKS[sid]


class Decision(BaseModel):
    quote: str = Field(max_length=20)
    approve: bool
    who: str = Field(max_length=60)
    note: str = Field(max_length=200)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=200)


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/rank")
def rank(rate: float = 60.0, week: float = 4000.0):
    if not (10 <= rate <= 500 and 500 <= week <= 50000):
        raise HTTPException(422, "Hourly cost 10 to 500, build week cost 500 to 50000.")
    return {"workflows": engine.rank(rate, week), "governance": engine.GOVERNANCE}


@app.get("/api/state")
def state(request: Request, response: Response):
    return {"quotes": [engine.check(q) for q in engine.QUOTES], **desk(request, response).state()}


@app.post("/api/run")
def run(request: Request, response: Response):
    return desk(request, response).run()


@app.post("/api/decide")
def decide(body: Decision, request: Request, response: Response):
    try:
        return desk(request, response).decide(body.quote, body.approve, body.who, body.note)
    except KeyError as exc:
        raise HTTPException(404, "That quote is not waiting.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/ask")
def ask(body: Question):
    art = engine.lookup(body.question)
    if not art:
        return {"found": False, "answer": "No procedure covers that, so there is no answer. Ask the process owner.", "source": None}
    answer, how = art["text"], "the article text"
    now = time.monotonic()
    while CALLS and now - CALLS[0] > 60:
        CALLS.popleft()
    if llm.configured() and len(CALLS) < CALLS_PER_MINUTE:
        CALLS.append(now)
        try:
            reply = llm.chat("Answer the question in one or two sentences using only the article. Add nothing.",
                             f"Article: {art['text']}\nQuestion: {body.question}", max_tokens=80, timeout=20.0)
            if set(findall(r"\d+", reply["text"])) <= set(findall(r"\d+", art["text"])):
                answer, how = reply["text"], f"model: {reply['label'] or reply['model']}"
        except llm.GatewayUnavailable:
            pass
    return {"found": True, "answer": answer, "how": how, "source": art}
