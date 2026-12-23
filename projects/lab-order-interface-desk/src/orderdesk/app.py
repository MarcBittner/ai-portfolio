from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .desk import Desk, Refused

STATIC = Path(__file__).parent / "static"


class Action(BaseModel):
    action: str
    lab_code: str = ""


def create_app() -> FastAPI:
    app = FastAPI(title="Lab order interface desk")
    app.state.desk = Desk()

    def desk() -> Desk:
        return app.state.desk

    def guard(step):
        try:
            return step()
        except Refused as e:
            raise HTTPException(409, str(e)) from e

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/api/state")
    def state():
        return desk().state()

    @app.post("/api/messages/{message_id}")
    async def act(message_id: str, body: Action):
        note = guard(lambda: desk().act(message_id, body.action, body.lab_code))
        return {"note": note, "state": desk().state()}

    @app.post("/api/sites/{site_id}/signoffs/{key}")
    async def sign(site_id: str, key: str):
        guard(lambda: desk().sign(site_id, key))
        return {"state": desk().state()}

    @app.post("/api/items/{item_id}/close")
    async def close(item_id: str):
        desk().close(item_id)
        return {"state": desk().state()}

    @app.get("/api/report")
    def report():
        return {"text": desk().report()}

    @app.post("/api/reset")
    async def reset():
        app.state.desk = Desk()
        return {"state": desk().state()}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
