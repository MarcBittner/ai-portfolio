from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import seed
from .core import Desk, Refused

STATIC = Path(__file__).parent / "static"
MAX_VISITORS = 300
MAX_TICKETS = 30


class Decision(BaseModel):
    decision: Literal["keep", "remove"]
    note: str = Field(default="", max_length=200)


class Ticket(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


def create_app() -> FastAPI:
    app = FastAPI(title="Lean team IT desk", docs_url=None, redoc_url=None)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    desks: OrderedDict[str, Desk] = OrderedDict()

    def desk(visitor: str) -> Desk:
        key = visitor[:40]
        if key not in desks:
            desks[key] = Desk()
            if len(desks) > MAX_VISITORS:
                desks.popitem(last=False)
        desks.move_to_end(key)
        return desks[key]

    def state(d: Desk, **extra) -> dict:
        return {
            "summary": d.summary(),
            "leavers": [p for p in d.people.values() if p["status"] == "leaving"],
            "accounts": [{**a, "name": d.people[a["person"]]["name"], "flags": d.flags(a)} for a in d.accounts.values()],
            "tickets": d.tickets[::-1],
            "licenses": d.licenses(),
            "report": d.report(),
            "sample": seed.SAMPLE_TICKET,
            **extra,
        }

    @app.exception_handler(Refused)
    def refused(_: Request, exc: Refused) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/state")
    async def get_state(x_visitor: str = Header(default="")) -> dict:
        return state(desk(x_visitor))

    @app.post("/api/reset")
    async def reset(x_visitor: str = Header(default="")) -> dict:
        desks.pop(x_visitor[:40], None)
        return state(desk(x_visitor))

    @app.post("/api/offboard/{person_id}")
    async def offboard(person_id: str, x_visitor: str = Header(default="")) -> dict:
        d = desk(x_visitor)
        if person_id not in d.people:
            raise HTTPException(404, "No such person.")
        return state(d, steps=d.offboard(person_id))

    @app.post("/api/access/{account_id}")
    async def access(account_id: str, body: Decision, x_visitor: str = Header(default="")) -> dict:
        d = desk(x_visitor)
        if account_id not in d.accounts:
            raise HTTPException(404, "No such account.")
        d.decide(account_id, body.decision, body.note)
        return state(d)

    @app.post("/api/tickets")
    async def ticket(body: Ticket, x_visitor: str = Header(default="")) -> dict:
        d = desk(x_visitor)
        if len(d.tickets) >= MAX_TICKETS:
            raise Refused("The demo queue is full. Press Reset.")
        added = d.add_ticket(body.text)
        return state(d, added=added)

    return app


app = create_app()
