import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .emit import terraform
from .engine import Board, Refused

HERE = Path(__file__).parent
PIPELINE = Path(os.environ.get("PIPELINE_FILE", HERE.parent.parent / "azure-pipelines.yml"))


class Promotion(BaseModel):
    service: str
    env: str
    approver: str = Field("", max_length=60)
    traffic: str = "peak"


class Fix(BaseModel):
    service: str


def create_app() -> FastAPI:
    app = FastAPI(title="monitor-gated-releases")
    board = Board()

    def guard(fn):
        try:
            return fn()
        except Refused as e:
            raise HTTPException(409, str(e)) from e

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/state")
    def state():
        return board.snapshot()

    @app.post("/api/promote")
    def promote(body: Promotion):
        result = guard(lambda: board.promote(body.service, body.env, body.approver, body.traffic))
        return {"result": result, "state": board.snapshot()}

    @app.post("/api/fix")
    def fix(body: Fix):
        message = guard(lambda: board.fix(body.service))
        return {"message": message, "state": board.snapshot()}

    @app.post("/api/reset")
    def reset():
        board.reset()
        return board.snapshot()

    @app.get("/api/monitors.tf", response_class=PlainTextResponse)
    def monitors():
        return terraform()

    @app.get("/api/pipeline.yml", response_class=PlainTextResponse)
    def pipeline():
        return PIPELINE.read_text()

    @app.get("/")
    def index():
        return FileResponse(HERE / "web" / "index.html")

    return app
