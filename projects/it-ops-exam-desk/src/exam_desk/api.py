from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .core import Desk, Refused

STATIC = Path(__file__).parent / "static"
MAX_VISITORS = 300


class Review(BaseModel):
    note: str = Field(default="", max_length=200)


def create_app() -> FastAPI:
    app = FastAPI(title="IT operations exam desk", docs_url=None, redoc_url=None)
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

    def state(d: Desk) -> dict:
        return {
            "indicators": d.indicators(),
            "requests": d.requests(),
            "people": [{**p, "id": k, "extra": d.extra_access(p),
                        "done": bool(p["access"]) if p["move"] == "Joiner" else not d.extra_access(p)}
                       for k, p in d.people.items()],
            "servers": [{**s, "id": k} for k, s in d.servers.items()],
            "systems": [{**s, "id": k} for k, s in d.systems.items()],
            "vendors": [{**v, "id": k} for k, v in d.vendors.items()],
            "tickets": d.tickets,
            "report": d.report(),
        }

    def act(visitor: str, change: Callable[[Desk], object]) -> dict:
        d = desk(visitor)
        try:
            change(d)
        except KeyError:
            raise HTTPException(404, "No such record.") from None
        return state(d)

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

    @app.post("/api/requests/{request_id}/close")
    async def close(request_id: str, x_visitor: str = Header(default="")) -> dict:
        if request_id not in ("access", "patching", "restores", "vendors"):
            raise HTTPException(404, "No such record.")
        return act(x_visitor, lambda d: d.close(request_id))

    @app.post("/api/moves/{person_id}")
    async def move(person_id: str, x_visitor: str = Header(default="")) -> dict:
        return act(x_visitor, lambda d: d.complete(person_id))

    @app.post("/api/servers/{server_id}/patch")
    async def patch(server_id: str, x_visitor: str = Header(default="")) -> dict:
        return act(x_visitor, lambda d: d.patch(server_id))

    @app.post("/api/systems/{system_id}/restore")
    async def restore(system_id: str, x_visitor: str = Header(default="")) -> dict:
        return act(x_visitor, lambda d: d.restore_test(system_id))

    @app.post("/api/vendors/{vendor_id}/review")
    async def review(vendor_id: str, body: Review, x_visitor: str = Header(default="")) -> dict:
        return act(x_visitor, lambda d: d.review(vendor_id, body.note))

    @app.post("/api/tickets/{ticket_id}/resolve")
    async def resolve(ticket_id: str, x_visitor: str = Header(default="")) -> dict:
        return act(x_visitor, lambda d: d.resolve(ticket_id))

    return app


app = create_app()
