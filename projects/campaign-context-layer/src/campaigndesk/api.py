from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import context, feeds
from .warehouse import Warehouse

app = FastAPI(title="Campaign context layer")
store = Warehouse()
PAGE = Path(__file__).parent / "web/index.html"


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=200)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/status")
def status():
    return store.status()


@app.post("/api/load")
def load():
    return store.load_tonight()


@app.post("/api/quarantine")
def quarantine():
    return store.quarantine()


@app.post("/api/reset")
def reset():
    store.reset()
    return store.status()


@app.post("/api/ask")
def ask(q: Question, request: Request):
    visitor = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "")
    with store.lock:
        return context.ask(store, q.question, visitor)


@app.get("/api/cards")
def cards():
    return [{**c, "agent_text": context.card_text(c)} for c in context.cards()]


@app.get("/api/clients")
def clients():
    return sorted({c[1] for c in feeds.CAMPAIGNS})


@app.get("/api/note")
def note(client: str):
    return context.client_note(store, client)
