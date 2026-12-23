import os
import tempfile
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from .store import Conflict, Store

STATIC = Path(__file__).parent / "static"
DB_PATH = os.environ.get("DB_PATH") or os.path.join(tempfile.gettempdir(), "voteloader.db")


class Link(BaseModel):
    row_id: int
    officeholder_id: int


class Drop(BaseModel):
    row_id: int


class Ruling(BaseModel):
    bill: str
    officeholder_id: int
    vote: Literal["yes", "no"]


class Winner(BaseModel):
    district: str


def create_app(path: str = DB_PATH) -> FastAPI:
    app = FastAPI(title="Officeholder vote loader")
    store = Store(path)

    @app.exception_handler(Conflict)
    def conflict(_: Request, exc: Conflict):
        return JSONResponse({"detail": str(exc)}, status_code=409)

    def done(action, *args):
        with store.lock:
            action(*args)
            return store.state()

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/state")
    def state():
        return store.state()

    @app.post("/api/load")
    def load():
        return done(store.load)

    @app.post("/api/link")
    def link(body: Link):
        return done(store.link, body.row_id, body.officeholder_id)

    @app.post("/api/drop")
    def drop(body: Drop):
        return done(store.drop, body.row_id)

    @app.post("/api/rule")
    def rule(body: Ruling):
        return done(store.rule, body.bill, body.officeholder_id, body.vote)

    @app.post("/api/winner")
    def winner(body: Winner):
        return done(store.add_winner, body.district)

    @app.post("/api/publish")
    def publish():
        return done(store.publish)

    @app.post("/api/reset")
    def reset():
        return done(store.reset)

    return app


app = create_app()
