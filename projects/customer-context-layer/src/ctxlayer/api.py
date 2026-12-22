from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import context, semantic
from .warehouse import Warehouse

STATIC = semantic.pathlib.Path(__file__).parent / "static"


class Decision(BaseModel):
    record_a: str
    record_b: str
    decision: Literal["approve", "reject"]


class Threshold(BaseModel):
    auto_merge_at: float = Field(ge=0.8, le=1.0)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=200)


class Audience(BaseModel):
    segments: list[str] = Field(min_length=1, max_length=5)


def create_app(built: str | None = None) -> FastAPI:
    app = FastAPI(title="customer-context-layer")
    wh = Warehouse(built)

    def state() -> dict:
        with wh.lock:
            return {**wh.summary(), "quality": wh.quality(), "auto_merge_at": wh.threshold(), **wh.pairs()}

    @app.get("/health")
    def health():
        return {"status": "ok", **wh.summary()}

    @app.get("/api/state")
    def get_state():
        return state()

    @app.post("/api/review")
    def review(body: Decision):
        try:
            wh.decide(body.record_a, body.record_b, body.decision)
        except KeyError as e:
            raise HTTPException(404, str(e.args[0])) from e
        return state()

    @app.post("/api/threshold")
    def threshold(body: Threshold):
        wh.set_threshold(body.auto_merge_at)
        return state()

    @app.post("/api/reset")
    def reset():
        wh.reset()
        return state()

    @app.post("/api/ask")
    def ask(body: Question, request: Request):
        return semantic.ask(wh, body.question, request.headers.get("x-forwarded-for", "")[:64])

    @app.get("/api/people")
    def people(q: str = ""):
        return wh.people(q[:40])

    @app.get("/api/people/{person_id}")
    def person(person_id: str):
        try:
            found = wh.person(person_id)
        except KeyError as e:
            raise HTTPException(404, str(e.args[0])) from e
        return context.context_pack(found)

    @app.get("/api/glossary")
    def glossary():
        return {kind: [{"name": k, **{f: v[f] for f in ("label", "definition", "owner", "sql")}}
                       for k, v in semantic.LAYER[kind].items()] for kind in ("metrics", "segments")}

    @app.post("/api/activation")
    def activation(body: Audience):
        try:
            return context.activation(wh, body.segments)
        except KeyError as e:
            raise HTTPException(422, str(e.args[0])) from e

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    return app
