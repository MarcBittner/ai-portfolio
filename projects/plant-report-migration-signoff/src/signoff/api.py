from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import note
from .engine import Project, Refused


class Reason(BaseModel):
    reason: str = ""


def create_app() -> FastAPI:
    app = FastAPI(title="Plant report migration sign-off")
    project = Project()

    def run(fn, *args):
        try:
            return fn(*args)
        except Refused as e:
            raise HTTPException(409, str(e)) from e

    def act(fn, *args):
        run(fn, *args)
        return project.state()

    @app.get("/")
    def index():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/state")
    def state():
        return project.state()

    @app.get("/api/lines")
    def lines(report: str, plant: str, month: str):
        return run(project.lines_behind, report, plant, month)

    @app.get("/api/changes/{key}/preview")
    def preview(key: str):
        return run(project.preview, key)

    @app.post("/api/changes/{key}/merge")
    def merge(key: str):
        return act(project.merge, key)

    @app.post("/api/changes/{key}/send-back")
    def send_back(key: str, body: Reason):
        return act(project.send_back, key, body.reason)

    @app.post("/api/reports/{key}/sign-off")
    def sign_off(key: str):
        return act(project.sign_off, key)

    @app.post("/api/note")
    def client_note():
        return note.draft(project.state())

    @app.post("/api/reset")
    def reset():
        return act(project.reset)

    return app
