import secrets
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, mail, orders, past, sheet
from .rules import Limit

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 500


@asynccontextmanager
async def lifespan(app):
    token = secrets.token_urlsafe(24)
    service = orders.start_service(token)
    app.state.orders = (f"http://127.0.0.1:{service.server_port}", token)
    app.state.sessions = OrderedDict()
    app.state.lock = threading.Lock()
    yield
    service.shutdown()
    service.server_close()


app = FastAPI(title="Supplier short payment check", lifespan=lifespan)


class Claim(BaseModel):
    mail: str = Field(min_length=1, max_length=1500)
    dollars: float = Field(50, ge=0, le=500)
    percent: float = Field(2, ge=0, le=5)

    def limit(self):
        return Limit(round(self.dollars * 100), self.percent)


class Answer(Claim):
    question: str = Field(max_length=80)
    agreed: bool
    by: str = Field(min_length=1, max_length=60)
    on: str = Field("", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    note: str = Field("", max_length=200)


def visitor(request, response):
    """This visitor's own ledger and answers, kept in memory only."""
    sid = request.cookies.get("sid", "")
    with request.app.state.lock:
        sessions = request.app.state.sessions
        if sid not in sessions:
            sid = secrets.token_urlsafe(18)
            sessions[sid] = (agent.Session(), threading.Lock())
            while len(sessions) > MAX_SESSIONS:
                sessions.popitem(last=False)
            response.set_cookie("sid", sid, httponly=True, samesite="lax")
        sessions.move_to_end(sid)
        return sid, *sessions[sid]


def order_client(request, sid):
    url, token = request.app.state.orders
    return orders.Client(url, token, sid)


def run_check(request, sid, session, claim):
    return agent.check(session, claim.mail, claim.limit(), order_client(request, sid))


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start(request: Request, response: Response):
    _, session, _ = visitor(request, response)
    return {"mails": mail.samples(), "ledger": agent.ledger_view(session)}


@app.post("/api/check")
def check(claim: Claim, request: Request, response: Response):
    sid, session, lock = visitor(request, response)
    with lock:
        return run_check(request, sid, session, claim)


@app.post("/api/answer")
def answer(body: Answer, request: Request, response: Response):
    sid, session, lock = visitor(request, response)
    with lock:
        if any(f"{kind}:{po}:{part}" == body.question for po, part, kind in session.facts):
            return run_check(request, sid, session, body)  # pressed twice: the first answer stands
        # The pending question is worked out again here, never taken from the page.
        try:
            pending = agent.pending(session, body.mail, body.limit(), order_client(request, sid))
        except orders.OrderSystemError:
            raise HTTPException(424, "The order system did not answer. Press the answer again.") from None
        if pending is None or pending.key != body.question:
            raise HTTPException(409, "That question is no longer open. Check the claim again.")
        try:
            if body.on:
                date.fromisoformat(body.on)
        except ValueError:
            raise HTTPException(422, "That date does not exist.") from None
        by, note = " ".join(body.by.split()), " ".join(body.note.split())
        if not by:
            raise HTTPException(422, "Say who is answering.")
        agent.answer(session, pending, body.agreed, by, body.on, note)
        return run_check(request, sid, session, body)


@app.post("/api/reset")
def reset(request: Request, response: Response):
    _, session, lock = visitor(request, response)
    with lock:
        session.facts.clear()
        session.ledger.clear()
    return {"ledger": []}


@app.get("/api/past")
def past_claims(dollars: float = Query(50, ge=0, le=500), percent: float = Query(2, ge=0, le=5)):
    limit = Limit(round(dollars * 100), percent)
    return {"with_sheet": past.run(limit), "without_sheet": past.run(limit, use_sheet=False)}


@app.get("/receiving.xlsx")
def spreadsheet():
    return FileResponse(sheet.PATH, filename="receiving.xlsx")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
