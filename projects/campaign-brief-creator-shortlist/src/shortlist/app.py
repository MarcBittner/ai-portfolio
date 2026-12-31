"""The web app: one page and two calls. Nothing a visitor sends is kept."""

import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import build, embed, reader, search
from .conditions import COUNTRIES, LEAVE_OUT, MAX_BRIEF, MAX_LOOKING, RIVALS, TOPICS, Conditions

STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    brief: str = Field(min_length=1, max_length=MAX_BRIEF)
    conditions: Conditions | None = None
    previous: Conditions | None = None


def open_store() -> search.Store:
    model_dir = os.environ.get("MODEL_DIR") or search.DEFAULT_MODEL_DIR
    model = embed.load(model_dir)
    path = os.environ.get("DATABASE_FILE")
    if not path:
        path = str(Path(tempfile.mkdtemp()) / "creators.db")
        briefs = Path(__file__).resolve().parents[2] / "eval" / "briefs.json"
        build.build(path, model, briefs if briefs.exists() else None)
    return search.Store(path, model=model)


def create_app(store: search.Store | None = None) -> FastAPI:
    store = store or open_store()
    app = FastAPI(title="Campaign brief to creator shortlist", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def small_bodies(request: Request, call_next):
        if request.method == "POST":
            length = request.headers.get("content-length", "")
            if not length.isdigit() or int(length) > MAX_BODY:
                return JSONResponse({"detail": "The request is too large."}, status_code=413)
        response = await call_next(request)
        response.headers["content-security-policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors *"
        response.headers["x-content-type-options"] = "nosniff"
        return response

    @app.get("/health")
    def health():
        return {"ok": True, "ranked_by": store.method}

    @app.get("/api/start")
    def start():
        return {
            "samples": reader.samples(),
            "options": {"countries": COUNTRIES, "topics": TOPICS, "rivals": RIVALS, "leave_out": LEAVE_OUT},
            "limits": {"brief": MAX_BRIEF, "looking_for": MAX_LOOKING},
            "creators": len(store.creators()), "posts": len(store.posts),
            "ranked_by": store.method, "measure": store.measured(),
            "query": (search.BY_MEANING if store.method == "meaning" else search.BY_WORDS).strip(),
        }

    @app.post("/api/find")
    def find(ask: Ask):
        if not ask.brief.strip():
            return JSONResponse({"detail": "Write a brief first."}, status_code=422)
        if ask.conditions is None:
            cond, read_by, note = reader.read(ask.brief)
        else:
            cond, read_by, note = ask.conditions, "you", ""
        return {"conditions": cond.model_dump(), "read_by": read_by, "note": note} | store.find(cond, ask.previous)

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
