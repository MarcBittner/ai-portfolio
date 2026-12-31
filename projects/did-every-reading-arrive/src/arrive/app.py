"""The web side: one page, three calls."""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from arrive.runs import Done, Gone, Runs

STATIC = Path(__file__).parent / "static"


class Cut(BaseModel):
    minutes: Literal[5, 20, 60]
    once: bool
    memory: Literal["large", "small"]


def create_app(dsn: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        runs = Runs(dsn or os.environ["DATABASE_URL"])
        app.state.runs = runs
        app.state.fleet = runs.fleet
        yield
        runs.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health():
        app.state.runs.reader.execute("SELECT 1")
        return {"ok": True}

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    @app.post("/api/runs")
    def cut(body: Cut):
        return app.state.runs.cut(body.minutes, body.once, body.memory)

    @app.post("/api/runs/{run}/restore")
    def restore(run: str):
        try:
            return app.state.runs.restore(run)
        except Gone:
            raise HTTPException(404, "This run was cleared. Cut the link again.") from None
        except Done:
            raise HTTPException(409, "The link is already back for this run. Cut the link again.") from None

    @app.delete("/api/runs/{run}", status_code=204)
    def reset(run: str):
        app.state.runs.reset(run)
        return Response(status_code=204)

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
