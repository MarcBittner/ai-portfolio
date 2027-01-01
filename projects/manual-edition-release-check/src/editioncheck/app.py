"""The web page and its API. Nothing a visitor sends is run, stored or used as text: only picks from lists."""

import os
import re
import secrets
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from .desk import BY_ID, QUESTIONS, Conflict, Desk

STATIC = Path(__file__).parent / "static"


class Build(BaseModel):
    repair: Literal["section", "attach", "restore"] | None = None


class Ask(BaseModel):
    question_id: str


def create_app(desk: Desk | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        app.state.desk = desk or Desk(os.environ.get("STATE_DIR", "/tmp/editioncheck"))
        yield

    app = FastAPI(title="Manual edition release check", lifespan=lifespan, docs_url=None, redoc_url=None,
                  openapi_url=None)

    @app.middleware("http")
    async def visitor_cookie(request: Request, call_next):
        visitor = request.cookies.get("visitor", "")
        fresh = not re.fullmatch(r"[0-9a-f]{12}", visitor)
        request.state.visitor = secrets.token_hex(6) if fresh else visitor
        response: Response = await call_next(request)
        if fresh and request.url.path != "/health":
            response.set_cookie("visitor", request.state.visitor, max_age=86400, httponly=True, samesite="lax")
        return response

    @app.exception_handler(Conflict)
    async def conflict(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html", headers={"cache-control": "no-cache"})

    @app.get("/api/state")
    def state(request: Request):
        return app.state.desk.state(request.state.visitor)

    @app.get("/api/questions")
    def questions():
        return [{"id": q["id"], "text": q["text"], "safety": q["safety"]} for q in QUESTIONS]

    @app.post("/api/build", status_code=202)
    def build(body: Build, request: Request):
        desk, visitor = app.state.desk, request.state.visitor
        recipe = desk.claim(visitor, body.repair)
        threading.Thread(target=desk.build_claimed, args=(visitor, recipe), daemon=True).start()
        return {"started": True}

    @app.get("/api/progress")
    def progress(request: Request):
        # no lock here: this has to answer while a build holds it
        return app.state.desk.progress.get(request.state.visitor) or {"done": 0, "total": 30, "running": False}

    @app.post("/api/ask")
    def ask(body: Ask, request: Request):
        if body.question_id not in BY_ID:
            return JSONResponse({"detail": "Pick one of the 30 questions."}, status_code=422)
        return app.state.desk.ask(request.state.visitor, body.question_id)

    @app.post("/api/rollback")
    def rollback(request: Request):
        return app.state.desk.rollback(request.state.visitor)

    @app.post("/api/reset")
    def reset(request: Request):
        return app.state.desk.reset(request.state.visitor)

    return app
